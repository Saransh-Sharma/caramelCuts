"""Resumable Mac sweep. Raters and synthesis are serialized for comparable latency."""
from pathlib import Path
import os,sys,subprocess,time,json,shutil,fcntl,argparse,random
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'Conversion'))
from convert import ALL,CAP,path_for
py=ROOT/'.venv/bin/python';raters=ROOT/'.raters/bin/python'
progress=ROOT/'Reports/progress.json';logs=ROOT/'logs'
pause=logs/'PAUSE'
def status(state,**kwargs):
    count=sum(1 for _ in (ROOT/'Benchmarks/Mac/evaluation').glob('*/*__*.json'))
    tmp=progress.with_suffix('.partial')
    tmp.write_text(json.dumps(dict(state=state,evaluation_generated=count,evaluation_target=480*len(ALL),
                                    timestamp=time.strftime('%Y-%m-%d %H:%M:%S %Z'),**kwargs),indent=2)+'\n')
    tmp.replace(progress)
def check():
    if pause.exists() or (logs/'PAUSE-SCORING').exists():
        status('paused');print('Paused before next stage.',flush=True);sys.exit(0)
    if shutil.disk_usage(ROOT).free<20*10**9:
        status('low_disk');sys.exit('Stopped with less than 20 GB free')
def call(*args):
    check()
    words=list(map(str,args));print(time.ctime(),*words,flush=True)
    status('running',operation=words[1:])
    # Refresh live counts even when one panel runs for several hours.
    with subprocess.Popen(words,cwd=ROOT) as child:
        while True:
            try:
                rc=child.wait(timeout=30)
                break
            except subprocess.TimeoutExpired:
                status('pausing' if pause.exists() else 'running', operation=words[1:])
    check()
    if rc:raise subprocess.CalledProcessError(rc,words)
def update():
    call(py,'Reports/build.py')
    call(py,'Reports/cards.py')
    if (ROOT/'Reports/rank.py').exists():call(py,'Reports/rank.py')
def score(split,models,complete=False):
    call(raters,'Benchmarks/score.py','--split',split,'--models',*models, *(['--require-complete'] if complete else []))
    update()
def run(split,models,part=None):
    call(py,'Benchmarks/run.py',split,'--models',*models,*(['--ids',*part] if part else []))
    score(split,models,part is None)
def select():
    results=json.loads((ROOT/'Benchmarks/Mac/evaluation/summary.json').read_text())
    finalists=['Original']
    for tier in CAP:
        rows=[]
        for name,m in results.items():
            if not name.startswith(tier+'-') or not m['coverage']['complete']:continue
            a=m['all']
            # Even the lowest storage bracket receives a diagnostic follow-up.
            score=(a['n_failed']+a['cap_hits'],a['wer_pct']+10*(5-(a['utmos'] or 0))+5*(1-(a['speaker_cosine'] or 0)))
            rows.append((score,name))
        if rows:finalists.append(min(rows)[1])
    ranking=ROOT/'Reports/rankings.json'
    if ranking.exists():
        for budget in json.loads(ranking.read_text())['rankings']['Mac']['budgets_mb'].values():
            for entry in budget.values():
                if isinstance(entry,dict) and entry.get('selected') in ALL:finalists.append(entry['selected'])
    return list(dict.fromkeys(finalists+['Lite-4','Balanced-4D','Balanced-5','Balanced-6C']))
def native_candidates(finalists, rankings):
    """Only the frozen finalists that passed both Python panels advance."""
    rows = rankings["models"]
    def passed(name):
        row = rows[name]
        return not row["evaluation_issues"] and not row["confirmation_issues"]
    if not passed("Original"):
        return []
    return [name for name in dict.fromkeys(finalists)
            if name in ALL and name != "Original" and passed(name)]

def confirm_native(finalists):
    ranking = json.loads((ROOT/"Reports/rankings.json").read_text())
    for name in native_candidates(finalists, ranking):
        args = ("Benchmarks/native_confirmation.py", "--model", name, "--schedule", "reference")
        call(py, *args, "--render")
        try:
            call(raters, *args, "--score")
        except subprocess.CalledProcessError as error:
            # A completed negative finding is distinct from a failed command.
            path = ROOT/"Benchmarks/Mac/native-confirmation"/(name+"__reference")/"summary.json"
            if error.returncode != 2 or not path.is_file():
                raise
            result = json.loads(path.read_text())
            if (result.get("model") != name or result.get("schedule") != "reference"
                    or result.get("status") != "complete" or result.get("qualified") is not False):
                raise
            print("Native confirmation did not qualify", name, result.get("reasons"), flush=True)
        call(py, "Reports/rank.py")

def sweep():
    missing=[m for m in ALL if not (path_for(m)/'manifest.json').exists()]
    if missing:raise RuntimeError('Missing: '+', '.join(missing))
    # Check all brackets early, using a fixed, disjoint subset of evaluation.
    order=ALL[1:];random.Random(697).shuffle(order)
    order=['Original']+order
    first=['evaluation_'+str(i).zfill(3) for i in (6,22,63,86)]
    lead=['Original','Balanced-5','Balanced-4D','Lite-Adaptive']
    run('evaluation',lead,first)
    rest=[m for m in order if m not in lead]
    for i in range(0,len(rest),4):
        run('evaluation',rest[i:i+4],first)
    # Finish the same 480 matched conditions/model. Save results after every model.
    priority=['Original','Balanced-5','Lite-Adaptive','Balanced-4D','Lite-4','Balanced-6C','Studio-6','Nano-Adaptive']
    for mid in dict.fromkeys(priority+order):
        run('evaluation',[mid])
    finalists=select()
    freeze=ROOT/'Reports/finalists.json'
    if freeze.exists():finalists=json.loads(freeze.read_text())
    else:freeze.write_text(json.dumps(finalists,indent=2)+'\n')
    run('confirmation',finalists)
    confirm_native(finalists)
    run('stress',order)
    for mode in ['fast','enhanced']:run(mode,finalists)
    run('dev',[m for m in ALL if m=='Original' or m.endswith('-Adaptive')])
    status('complete')
if __name__=='__main__':
    lock=(logs/'sweep.lock').open('a+')
    try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:sys.exit('A sweep is already running.')
    lock.seek(0);lock.truncate();lock.write(str(os.getpid()));lock.flush()
    try:sweep()
    except Exception as err:
        status('error',error=str(err));raise
