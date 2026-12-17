"""Read live completion counts without disturbing the running benchmark."""
from pathlib import Path
import json,subprocess,os,shutil,datetime
root=Path(__file__).resolve().parents[1]
folder=root/'Benchmarks/Mac'
progress=root/'Reports/progress.json'
def summary():
    status=json.loads(progress.read_text()) if progress.exists() else {'state':'not started'}
    def clips(name):
        d=folder/name
        cnt=sum(1 for _ in d.glob('*/*__*.json'))
        scores=d/'scores.jsonl'
        return cnt,sum(1 for row in scores.open() if row.strip()) if scores.exists() else 0
    return status,{s:clips(s) for s in ['pilot','evaluation','confirmation','stress','fast','enhanced','dev']}
def main():
    s,groups=summary()
    label=f'gui/{os.getuid()}/local.carameleval.{os.getuid()}'
    info=subprocess.run(['launchctl','print',label],text=True,capture_output=True)
    active='state = running' in info.stdout
    state=s.get('state')
    if state=='running' and not active:
        import fcntl
        with (root/'logs/sweep.lock').open('a') as lock:
            try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:active=True
        if not active:state='interrupted'
    if active:state='pausing' if (root/'logs/PAUSE').exists() else 'running'
    print('The Listening Bench   /   Bits & Breath   /   '+state.upper()+'   /   '+datetime.datetime.now().strftime('%d %b %Y, %H:%M'))
    print('Panel               Attempted    Scored')
    for split,(n,k) in groups.items():
        if n or split=='evaluation':print(f'{split:<20}{n:>7,}   {k:>7,}')
    n=groups['evaluation'][0]; total=s.get('evaluation_target',9120)
    print(f'\nMain evaluation   {n:,} of {total:,}  ({n/total:.1%})')
    print(f'Free disk space   {shutil.disk_usage(root).free/1e9:.1f} GB')
    if 'error' in s:print(s['error'])
    if active and s.get('operation'):print('Stage             '+' '.join(s['operation'])[:112])
    if state in ['paused','interrupted','error','low_disk']: print('Use Resume benchmarks.command once ready.')
    print('\nThe report refreshes after each scoring stage.\n'+str(root/'Reports/index.html'))
if __name__=='__main__':main()
