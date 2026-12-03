"""Failure trace: for each failed practice patch, run the competition's verify_task (official_verify.py) and keep the
failing test's output; one snapshot at a time to stay inside the disk allowance. Writes trace/verdicts/<agent>__<task>.json."""
import json,glob,os,subprocess,sys,shutil,pandas as pd
W="/tmp/claude-0/trace"; S="/tmp/claude-0/-home-user/89bd4c75-311e-5920-93bd-55a2d8eaf844/scratchpad"
SRC={"31B-e8":["/tmp/claude-0/res2/devset-c31be8-c1","/tmp/claude-0/res2/devset-c31be8-c2","/tmp/claude-0/res2/devset-c31be8-c3","/tmp/claude-0/res3/devset-c31be8-c4"],
 "cpub":["/tmp/claude-0/res2/cpub-c%d"%n for n in (1,2,3,4)],"cpubtests":["/tmp/claude-0/res7/devset-cpubtests-c%d"%n for n in (1,2,3,4)],
 "cpubbig":["/tmp/claude-0/res2/devset-cpubbig-48"],"31B-e8-fix":["/tmp/claude-0/res14/devset-c31be8fix-c%d"%n for n in (1,2,4)]}
def patch_of(ag,i):
    for p in SRC[ag]:
        for f in glob.glob(f"{p}/working/tasks/{i}/result.json"): return json.load(open(f)).get("patch") or ""
    return ""
df=pd.read_csv(f"{S}/attrib_runs.csv"); df=df[(df.solved==0)&(df.no_patch==0)]
only=sys.argv[1:]  # optional task ids
tasks=sorted(set(df.task)) if not only else only
os.makedirs(f"{W}/verdicts",exist_ok=True)
env={**os.environ,"KAGGLE_API_TOKEN":os.environ.get("KAGGLE_API_KEY",""),"TAIL":"30000"}
for t in tasks:
    todo=[(r.agent,t) for r in df[df.task==t].itertuples() if not os.path.exists(f"{W}/verdicts/{r.agent}__{t}.json")]
    if not todo: continue
    snap=f"{W}/snapshots"; shutil.rmtree(snap,ignore_errors=True); os.makedirs(snap)
    d=subprocess.run(["kaggle","competitions","download","-c","gemma-4-developer-agent","-f",f"snapshots/{t}.tgz","-p",W,"-q"],env=env,capture_output=True,text=True)
    for z in glob.glob(f"{snap}/*.zip"):
        subprocess.run(["unzip","-q","-o",z,"-d",snap]); os.remove(z)
    if not glob.glob(f"{snap}/{t}.tgz"): print(t,"snapshot download failed",d.stderr[-200:],flush=True); continue
    for ag,_ in todo:
        pf=f"{W}/p.jsonl"; open(pf,"w").write(json.dumps({"instance_id":t,"patch":patch_of(ag,t)})+"\n")
        out=f"{W}/v.jsonl"; shutil.rmtree(f"{W}/r",ignore_errors=True)
        subprocess.run(["prlimit","--as=8589934592","--", "/tmp/claude-0/evalvenv/bin/python","/home/user/health-transformation-lab-nlp/kaggle/official_verify.py","--tasks","/tmp/claude-0/devset-tasks/tasks.jsonl","--snapshots-dir",snap,"--submission-dir","/tmp/claude-0/agent-pubbundle","--results-dir",f"{W}/r","--patch","file","--patch-file",pf,"--task-ids",t,"--concurrency","1","--out",out],env=env,capture_output=True,text=True,timeout=1500)
        try: v=json.loads(open(out).readline())
        except Exception as e: v={"instance_id":t,"error":f"no verdict: {e}"}
        v["agent"]=ag; json.dump(v,open(f"{W}/verdicts/{ag}__{t}.json","w"))
        print(t,ag,"resolved",v.get("resolved"),"exit",v.get("test_exit_code"),flush=True)
    shutil.rmtree(snap,ignore_errors=True)
print("done",flush=True)
