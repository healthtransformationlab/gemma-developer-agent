"""analysis/twins.py names the unchanged twins of changed functions (#128)."""
import importlib.util
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("twins", ROOT / "analysis" / "twins.py")
tw = importlib.util.module_from_spec(spec)
sys.modules["twins"] = tw
spec.loader.exec_module(tw)

MODELS = '''
class Response:
    def read(self):
        return b"".join(self.iter_bytes())

    async def aread(self):
        return b"".join([part async for part in self.aiter_bytes()])

    def iter_bytes(self, chunk_size=None):
        yield b""

    async def aiter_bytes(self, chunk_size=None):
        yield b""

    def json(self, **kwargs):
        return {}
'''

APPLICATIONS = '''
class FastAPI(Starlette):
    def get(self, path, *, response_model=None, status_code=None, tags=None, dependencies=None, summary=None):
        return self.router.get(path, response_model=response_model, status_code=status_code)
'''

ROUTING = '''
class APIRouter(Router):
    def get(self, path, *, response_model=None, status_code=None, tags=None, dependencies=None, summary=None,
            deprecated=None):
        return self.api_route(path)

    def include_router(self, router, *, prefix="", tags=None):
        return None


def get_request_handler(dependant, body_field=None, status_code=None):
    return None
'''

CLIENTS = '''
class BaseClient:
    def __init__(self, auth=None):
        self.auth = auth


class Client(BaseClient):
    def __init__(self, auth=None):
        super().__init__(auth)

    def send(self, request, *, stream=False, auth=None):
        return request


class AsyncClient(BaseClient):
    def __init__(self, auth=None):
        super().__init__(auth)

    async def send(self, request, *, stream=False, auth=None):
        return request


class Other:
    def send(self, message):
        return message
'''

TESTS = '''
def test_read():
    pass


async def atest_read():
    pass
'''


def _repo(root: Path) -> Path:
    for rel, text in {
        "pkg/models.py": MODELS,
        "pkg/applications.py": APPLICATIONS,
        "pkg/routing.py": ROUTING,
        "pkg/clients.py": CLIENTS,
        "tests/test_models.py": TESTS,
    }.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(textwrap.dedent(text).lstrip())
    return root


def _listed(root, changed, **kwargs):
    return {(t.file, t.qualname, t.kind_code) for t in tw.list_twins(root, changed, **kwargs)}


def test_a_sync_method_lists_its_async_twin_and_back(tmp_path):
    root = _repo(tmp_path)
    assert _listed(root, [("pkg/models.py", "Response.read")]) == {("pkg/models.py", "Response.aread", "sync_async")}
    assert _listed(root, [("pkg/models.py", "Response.aiter_bytes")]) == {
        ("pkg/models.py", "Response.iter_bytes", "sync_async")
    }


def test_a_twin_already_changed_is_not_listed(tmp_path):
    root = _repo(tmp_path)
    assert _listed(root, [("pkg/models.py", "Response.read"), ("pkg/models.py", "Response.aread")]) == set()


def test_a_mirrored_signature_in_another_file_is_listed(tmp_path):
    root = _repo(tmp_path)
    got = _listed(root, [("pkg/applications.py", "FastAPI.get")])
    assert got == {("pkg/routing.py", "APIRouter.get", "shared_params")}
    twin = tw.list_twins(root, [("pkg/applications.py", "FastAPI.get")])[0]
    assert (twin.of_file, twin.of_qualname) == ("pkg/applications.py", "FastAPI.get")


def test_a_function_that_shares_a_name_or_one_parameter_is_not_a_twin(tmp_path):
    root = _repo(tmp_path)
    assert _listed(root, [("pkg/routing.py", "APIRouter.include_router")]) == set()
    assert _listed(root, [("pkg/models.py", "Response.json")]) == set()
    assert _listed(root, [("pkg/routing.py", "get_request_handler")]) == set()


def test_a_sync_class_and_its_async_class_pair_every_same_named_method(tmp_path):
    root = _repo(tmp_path)
    assert _listed(root, [("pkg/clients.py", "Client.send")]) == {("pkg/clients.py", "AsyncClient.send", "sync_async")}
    assert _listed(root, [("pkg/clients.py", "Client.__init__")]) == {
        ("pkg/clients.py", "AsyncClient.__init__", "sync_async")
    }


def test_sibling_classes_share_a_direct_base_and_dunders_are_not_twins_there(tmp_path):
    root = tmp_path
    (root / "pkg").mkdir()
    (root / "pkg" / "shapes.py").write_text(textwrap.dedent('''
        class Shape:
            def area(self):
                return 0

        class Square(Shape):
            def area(self):
                return 1

            def __repr__(self):
                return "Square"

        class Circle(Shape):
            def area(self):
                return 2

            def __repr__(self):
                return "Circle"
    ''').lstrip())
    assert _listed(root, [("pkg/shapes.py", "Square.area")]) == {("pkg/shapes.py", "Circle.area", "sibling_method")}
    assert _listed(root, [("pkg/shapes.py", "Square.__repr__")]) == set()


def test_the_parameter_share_is_a_setting(tmp_path):
    root = _repo(tmp_path)
    assert _listed(root, [("pkg/applications.py", "FastAPI.get")], param_share=0.95) == set()


def test_test_files_are_never_indexed(tmp_path):
    root = _repo(tmp_path)
    files = {f.file for f in tw.index_functions(root)}
    assert "tests/test_models.py" not in files
    assert "pkg/models.py" in files


def test_changed_functions_maps_a_diff_to_the_function_around_each_line(tmp_path):
    root = _repo(tmp_path)
    patch = textwrap.dedent('''
        diff --git a/pkg/models.py b/pkg/models.py
        --- a/pkg/models.py
        +++ b/pkg/models.py
        @@ -1,4 +1,5 @@
         class Response:
             def read(self):
        -        return b"".join(self.iter_bytes())
        +        data = b"".join(self.iter_bytes())
        +        return data

        diff --git a/tests/test_models.py b/tests/test_models.py
        --- a/tests/test_models.py
        +++ b/tests/test_models.py
        @@ -1,2 +1,2 @@
         def test_read():
        -    pass
        +    assert True
    ''').lstrip()
    assert tw.changed_functions(root, patch) == {("pkg/models.py", "Response.read")}


def test_changed_functions_counts_lines_appended_to_a_body_but_not_a_new_function(tmp_path):
    root = _repo(tmp_path)
    patch = textwrap.dedent('''
        diff --git a/pkg/routing.py b/pkg/routing.py
        --- a/pkg/routing.py
        +++ b/pkg/routing.py
        @@ -6,2 +6,3 @@ class APIRouter(Router):
             def include_router(self, router, *, prefix="", tags=None):
                 return None
        +        # unreachable note
        @@ -11,0 +13,4 @@
        +
        +
        +def brand_new(a, b, c):
        +    return a
    ''').lstrip()
    assert tw.changed_functions(root, patch) == {("pkg/routing.py", "APIRouter.include_router")}
