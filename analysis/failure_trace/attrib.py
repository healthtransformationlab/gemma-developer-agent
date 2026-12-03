import json,glob,re,csv,numpy as np,pandas as pd
pd.set_option("display.width",200); pd.set_option("display.max_columns",20)
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold, cross_val_predict
from sklearn.metrics import roc_auc_score
from sklearn.inspection import permutation_importance
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
T={json.loads(l)["instance_id"]:json.loads(l) for l in open("/tmp/claude-0/devset-tasks/tasks.jsonl")}
ref_ok={r["instance_id"] for r in csv.DictReader(open("/home/user/health-transformation-lab-nlp/data/tasks/official_agent_runs/devset_controls.csv")) if r["patch_source_code"]=="reference" and r["is_resolved"]=="True"}
def files(p): return set(re.findall(r"^\+\+\+ b/(\S+)",p or "",re.M))
def added(p): return sum(1 for x in (p or "").splitlines() if x.startswith("+") and not x.startswith("+++"))
AG={"31B-e8":["/tmp/claude-0/res2/devset-c31be8-c1","/tmp/claude-0/res2/devset-c31be8-c2","/tmp/claude-0/res2/devset-c31be8-c3","/tmp/claude-0/res3/devset-c31be8-c4"],
    "cpub":["/tmp/claude-0/res2/cpub-c%d"%n for n in (1,2,3,4)],
    "cpubtests":["/tmp/claude-0/res7/devset-cpubtests-c%d"%n for n in (1,2,3,4)],
    "cpubbig":["/tmp/claude-0/res2/devset-cpubbig-48"],
    "31B-e8-fix":["/tmp/claude-0/res14/devset-c31be8fix-c%d"%n for n in (1,2,4)]}
rows=[]
for ag,pats in AG.items():
    for pat in pats:
        for d in glob.glob(pat+"/working/tasks/*"):
            try: r=json.load(open(d+"/result.json"))
            except: continue
            i=r["instance_id"]; t=T.get(i)
            if not t: continue
            reff=files(t["patch"]); stmt=t.get("problem_statement","")
            calls=0; first_edit=None; trav=0; read_ref=False; prompt_toks=[]; tests_run=0; own_script=0; edit_fail=0
            for tp in glob.glob(d+"/results/traces/*.json"):
                for s in json.load(open(tp))["steps"]:
                    m=s.get("metrics") or {}
                    if m.get("prompt_tokens"): prompt_toks.append(m["prompt_tokens"])
                    for tc in (s.get("tool_calls") or []):
                        calls+=1; n=tc.get("function_name"); a=json.dumps(tc.get("arguments")); o=str((s.get("observation") or {}).get("content",""))
                        if n=="write_file" and "traversal" in o.lower(): trav+=1
                        if n=="read_file" and any(f in a for f in reff): read_ref=True
                        if n=="edit_file" and ('"status": "error"' in o or "not found" in o.lower()): edit_fail+=1
                        if first_edit is None and n in("edit_file","write_file") and '"status": "ok"' in o.replace("'",'"'): first_edit=calls
                        if n=="run_command" and "pytest" in a: tests_run+=1
                        if n=="run_command" and re.search(r"python3? (/tmp/|-c)",a) and "/tmp/h/" not in a: own_script+=1
            comp=sum(1 for x,y in zip(prompt_toks,prompt_toks[1:]) if x-y>1500)
            ag_files=files(r.get("patch"))
            rows.append(dict(agent=ag,task=i,solved=int(bool((r.get("verification") or {}).get("is_resolved"))),
                fix_lines=added(t["patch"]),fix_files=len(reff),issue_words=len(stmt.split()),repo=i.split("_")[0],
                hints=int(bool((t.get("hints_text") or "").strip())),
                calls=calls,first_edit_call=first_edit if first_edit else calls+1,refused_writes=trav,read_fix_file=int(read_ref),
                compactions=comp,tests_run=tests_run,own_scripts=own_script,edit_failures=edit_fail,
                hit_time_cap=int(bool(r.get("agent_error"))),seconds=r.get("agent_phase_seconds",0),
                patched_all_fix_files=int(bool(ag_files) and reff<=ag_files),patched_any_fix_file=int(bool(ag_files & reff)),no_patch=int(not ag_files)))
df=pd.DataFrame(rows)
solved_any=set(df[df.solved==1].task); passable=ref_ok|solved_any
df=df[df.task.isin(passable)].copy()
df["repo_rich"]=(df.repo=="rich").astype(int); df["repo_fastapi"]=(df.repo=="fastapi").astype(int)
for a in AG: df["agent_"+a]=(df.agent==a).astype(int)
print(f"{len(df)} runs on {df.task.nunique()} passable tasks; solved {df.solved.sum()}")
TASK=["fix_lines","fix_files","issue_words","hints","repo_rich","repo_fastapi"]
AGENT=["agent_"+a for a in AG if a!="31B-e8"]
BEHAV=["first_edit_call","refused_writes","read_fix_file","compactions","tests_run","own_scripts","edit_failures","hit_time_cap","calls"]
OUT=["patched_any_fix_file","patched_all_fix_files","no_patch"]
g=df.task; y=df.solved
def fit(cols,label):
    X=df[cols].values
    gb=GradientBoostingClassifier(random_state=0,max_depth=3,n_estimators=200,learning_rate=0.05)
    p=cross_val_predict(gb,X,y,groups=g,cv=GroupKFold(5),method="predict_proba")[:,1]
    auc=roc_auc_score(y,p)
    gb.fit(X,y); pi=permutation_importance(gb,X,y,n_repeats=20,random_state=0,scoring="roc_auc")
    lr=make_pipeline(StandardScaler(),LogisticRegression(max_iter=2000,C=0.5)).fit(X,y); co=lr[-1].coef_[0]
    print(f"\n== {label}: out-of-task AUC {auc:.2f}")
    for c,imp,cf in sorted(zip(cols,pi.importances_mean,co),key=lambda z:-z[1]):
        print(f"  {c:24s} importance {imp:+.3f}   direction {'+' if cf>0 else '-'} ({cf:+.2f} per SD)")
    return auc
fit(TASK,"A. task facts only (knowable before the run)")
fit(TASK+AGENT,"B. task facts + which agent")
fit(TASK+AGENT+BEHAV,"C. + what the agent did")
fit(TASK+AGENT+BEHAV+OUT,"D. + where its patch landed (diagnostic, not predictive)")
# stage table
def stage(r):
    if r.solved: return "1 solved"
    if r.no_patch: return "2 no patch"
    if not r.patched_any_fix_file: return "3 patched only other files"
    if not r.patched_all_fix_files: return "4 patched some of the fix's files"
    return "5 patched all the fix's files, tests still fail"
df["stage"]=df.apply(stage,axis=1)
df["size"]=pd.cut(df.fix_lines,[0,5,15,40,10000],labels=["1-5","6-15","16-40","41+"])
print("\n== Where runs end, by fix size (all agents)")
print(pd.crosstab(df["size"],df["stage"],margins=True))
print("\n== no-patch runs: time cap hit", int(df[df.stage=="2 no patch"].hit_time_cap.sum()), "of", int((df.stage=="2 no patch").sum()))
df.to_csv("/tmp/claude-0/-home-user/89bd4c75-311e-5920-93bd-55a2d8eaf844/scratchpad/attrib_runs.csv",index=False)
