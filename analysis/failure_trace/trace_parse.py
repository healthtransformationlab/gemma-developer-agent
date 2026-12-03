import json,glob,re,pandas as pd
S="/tmp/claude-0/-home-user/89bd4c75-311e-5920-93bd-55a2d8eaf844/scratchpad"
F=pd.read_csv(f"{S}/func_runs.csv")
rows=[]
for f in glob.glob("/tmp/claude-0/trace/verdicts/*.json"):
    v=json.load(open(f)); t=v.get("output_tail","") or ""; ag,task=f.split("/")[-1][:-5].split("__")
    ex=v.get("test_exit_code"); fails=re.findall(r"^FAILED (\S+)",t,re.M); errs=re.findall(r"^ERROR (\S+)",t,re.M)
    elines=[l[1:].strip() for l in t.splitlines() if l.startswith("E ")]
    frames=[(m.group(1),m.group(3)) for m in re.finditer(r"^(\S+\.py):(\d+): in (\w+)",t,re.M)]
    lib=[fr for fr in frames if not re.search(r"(^|/)(tests?|testing)/|/site-packages/|conftest",fr[0])]
    lastloc=re.findall(r"^(\S+\.py):\d+: (\w+)$",t,re.M)
    etxt=" ".join(elines)
    if ex==-9 or "MemoryError" in t: kind="ran out of memory"
    elif v.get("error") or ex is None: kind="verifier error"
    elif "Timeout" in t or "timed out" in t.lower(): kind="tests timed out"
    elif errs and not fails or "ERROR collecting" in t or "errors during collection" in t: kind="tests could not import or collect"
    elif "DID NOT RAISE" in etxt or "Failed: DID NOT" in t: kind="expected exception not raised"
    elif re.search(r"\b(ImportError|ModuleNotFoundError|AttributeError|NameError)\b",etxt+" "+" ".join(n for _,n in lastloc)): kind="missing or wrong name (import/attribute)"
    elif re.search(r"Regex pattern did not match|match=|does not match",etxt): kind="exception raised, message wrong"
    elif lib: kind="library raised an exception"
    elif re.search(r"\bassert\b|AssertionError",etxt+t[-400:]): kind="wrong value (assertion)"
    else: kind="other"
    rows.append(dict(agent=ag,task=task,error_kind=kind,failed_tests=len(fails),error_tests=len(errs),
        lib_frames=";".join(f"{a}:{b}" for a,b in lib[-3:]),first_E=(elines[0][:160] if elines else "")))
E=pd.DataFrame(rows)
M=E.merge(F[["agent","task","fstage","ref_raise","ref_new_def","ref_new_class","ref_units","hit_units","missed_units"]],on=["agent","task"],how="left")
M.to_csv(f"{S}/trace_labels.csv",index=False)
print(len(M),"failed patches traced on",M.task.nunique(),"tasks")
print("\n== Error kind"); print(M.error_kind.value_counts().to_string())
print("\n== Error kind by function-level stage"); print(pd.crosstab(M.error_kind,M.fstage).to_string())
print("\n== Fixes that must add a raise: error kinds"); print(M[M.ref_raise>0].error_kind.value_counts().to_string())
print("\n== Fixes that must add a new function/class: error kinds"); print(M[(M.ref_new_def>0)|(M.ref_new_class>0)].error_kind.value_counts().to_string())
