import json,glob,re,collections,pandas as pd
T={json.loads(l)["instance_id"]:json.loads(l) for l in open("/tmp/claude-0/devset-tasks/tasks.jsonl")}
df=pd.read_csv("/tmp/claude-0/-home-user/89bd4c75-311e-5920-93bd-55a2d8eaf844/scratchpad/attrib_runs.csv")
SRC={"31B-e8":["/tmp/claude-0/res2/devset-c31be8-c1","/tmp/claude-0/res2/devset-c31be8-c2","/tmp/claude-0/res2/devset-c31be8-c3","/tmp/claude-0/res3/devset-c31be8-c4"],
 "cpub":["/tmp/claude-0/res2/cpub-c%d"%n for n in (1,2,3,4)],"cpubtests":["/tmp/claude-0/res7/devset-cpubtests-c%d"%n for n in (1,2,3,4)],
 "cpubbig":["/tmp/claude-0/res2/devset-cpubbig-48"],"31B-e8-fix":["/tmp/claude-0/res14/devset-c31be8fix-c%d"%n for n in (1,2,4)]}
def patch_of(ag,i):
    for p in SRC[ag]:
        for f in glob.glob(f"{p}/working/tasks/{i}/result.json"): return json.load(open(f)).get("patch") or ""
    return ""
def units(p):
    """(file, enclosing def/class from the hunk header) for each hunk; plus added defs/params/raises."""
    out=set(); cur=None; adds=collections.Counter()
    for line in (p or "").splitlines():
        if line.startswith("+++ b/"): cur=line[6:]
        elif line.startswith("@@") and cur and cur.endswith(".py"):
            m=re.search(r"@@.*@@\s*(?:async\s+)?(def|class)\s+(\w+)",line)
            out.add((cur, m.group(2) if m else "<module>"))
        elif line.startswith("+") and not line.startswith("+++"):
            s=line[1:].strip()
            if re.match(r"(async\s+)?def\s",s): adds["new_def"]+=1
            if s.startswith("class "): adds["new_class"]+=1
            if s.startswith("raise "): adds["raise"]+=1
            if re.match(r"(if|elif)\s",s): adds["branch"]+=1
            if "import " in s and (s.startswith("import") or s.startswith("from")): adds["import"]+=1
    return out,adds
rows=[]
for _,r in df.iterrows():
    t=T[r.task]; ru,ra=units(t["patch"]); au,_=units(patch_of(r.agent,r.task))
    rf={u for u in ru if not re.search(r"(^|/)tests?/",u[0])}
    rows.append(dict(task=r.task,agent=r.agent,solved=r.solved,stage=r["stage"] if "stage" in r else None,
        ref_units=len(rf),agent_units=len(au),hit_units=len(rf&au),missed_units=len(rf-au),extra_units=len(au-rf),
        ref_new_def=ra["new_def"],ref_new_class=ra["new_class"],ref_raise=ra["raise"],ref_branch=ra["branch"],ref_import=ra["import"]))
F=pd.DataFrame(rows)
def stage(r):
    if r.solved: return "solved"
    if r.agent_units==0: return "no patch"
    if r.hit_units==0: return "no fix function touched"
    if r.missed_units>0: return "some fix functions touched"
    return "all fix functions touched, still fails"
F["fstage"]=F.apply(stage,axis=1)
print("== Failures by function-level stage (all agents, passable tasks)")
print(F.fstage.value_counts().to_string())
print("\n== Solve rate by what the REAL fix has to add (task label from the reference patch)")
for c in ["ref_new_def","ref_new_class","ref_raise","ref_branch","ref_import"]:
    g=F.groupby(F[c]>0).solved.agg(["sum","count"]); print(f"{c:15s} needs it: {int(g.loc[True,'sum']) if True in g.index else 0}/{int(g.loc[True,'count']) if True in g.index else 0}   doesn't: {int(g.loc[False,'sum'])}/{int(g.loc[False,'count'])}")
print("\n== Solve rate by number of functions the real fix changes")
F["nfun"]=pd.cut(F.ref_units,[-1,1,2,4,100],labels=["1","2","3-4","5+"])
print(F.groupby("nfun").solved.agg(["sum","count"]).to_string())
print("\n== Among failures that touched every fix FILE but tests fail: did they touch every fix FUNCTION?")
sub=F[(F.solved==0)&(F.agent_units>0)&(F.hit_units>0)]
print("touched all fix functions:",int((sub.missed_units==0).sum()),"| missed some:",int((sub.missed_units>0).sum()),"| also edited other functions:",int((sub.extra_units>0).sum()),"of",len(sub))
F.to_csv("/tmp/claude-0/-home-user/89bd4c75-311e-5920-93bd-55a2d8eaf844/scratchpad/func_runs.csv",index=False)
