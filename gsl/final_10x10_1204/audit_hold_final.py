from pathlib import Path
import csv,json,hashlib

root=Path('C:/Users/succe/Desktop/codex/1204_GSL_Final')
out=root/'diagnostic_results'
def read(path):
    with path.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def flag(v):return v.lower() in ('1','true')
def runs(loss):
    values=[];length=0
    for b in loss+[False]:
        if b:length+=1
        elif length:values.append(length);length=0
    return values
metrics=read(out/'episode_runs.csv');checked=0
for grid in ['6x11','20x20','36x36']:
    for rep in range(1,11):
        target=out/grid/f'repeat_{rep:02d}'
        P=read(target/'hold_packets.csv');L=read(target/'hold_decisions.csv')
        ids={r['servingSatID'] for r in L}
        assert len(ids)==1 and all(not flag(r['handoverEvent']) for r in L)
        assert len(P)==36000
        loss=[]
        for k,row in enumerate(P,1):
            assert int(row['packetID'])==k
            b=flag(row['lost']);loss.append(b)
            assert not flag(row['handover_loss']) and not flag(row['outage_loss']) and not flag(row['outcome_pending'])
            assert b==flag(row['phy_loss'])
            assert b != flag(row['received'])
        lengths=runs(loss);multi=[n for n in lengths if n>=2]
        M=next(r for r in metrics if r['grid']==grid and int(r['repeat'])==rep and r['policy']=='hold_initial')
        assert abs(float(M['loss_pct'])-sum(loss)/360)<1e-10
        assert float(M['maxLength'])==max(lengths)
        assert float(M['burstCount_ge2'])==len(multi)
        assert abs(float(M['meanLength_ge2'])-sum(multi)/len(multi))<1e-10
        exported=read(target/'hold_loss_runs.csv')
        assert lengths==[int(r['length_packets']) for r in exported]
        checked+=len(P)
assert len(metrics)==60
local=read(out/'switch_summary.csv');pairs=read(out/'switch_pairs.csv')
for row in local:
    P=[p for p in pairs if p['grid']==row['grid']]
    assert len(P)==int(row['switchProbes'])
    b=sum(float(p['DDQN_peak_10s'])<float(p['hold_peak_10s']) for p in P)
    e=sum(float(p['DDQN_peak_10s'])==float(p['hold_peak_10s']) for p in P)
    w=len(P)-b-e
    assert [b,e,w]==[int(row[x]) for x in ['DDQN_shorter','equalPeak','DDQN_longer']]
    assert all(0<=float(p['time_s'])<=590 and p['currentID']!=p['DDQN_ID'] for p in P)
assert 'PASS:' in (out/'BRANCH_VERIFICATION.txt').read_text()
latest=(root/'results/latest_result.txt').read_text(encoding='utf-8-sig').strip()
model=root/'results'/latest/'agent_10x10_0100.mat'
old=json.loads((root/'archive_sha256.json').read_text(encoding='utf8'))
expected=next(x['sha256'] for x in old if x['path']==model.relative_to(root).as_posix())
assert hashlib.sha256(model.read_bytes()).hexdigest()==expected
result={'status':'PASS','hold_episodes':30,'hold_packets_independently_checked':checked,'replayed_DDQN_episodes':30,'switch_pairs':len(pairs),'frozen_model_file_unchanged':True,'branch_audit':(out/'BRANCH_VERIFICATION.txt').read_text().strip()}
(out/'independent_verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
S=read(out/'episode_summary.csv')
lines=['10x10에서 100회 학습한 동일 모델의 위성 유지·전환 진단','진단 중 재학습 없음. 기존 환경·보상·Q 마진(0.02)·PHY·평가 시드 그대로.','', '1. 첫 위성 600초 유지 vs DDQN (크기별 10회 평균)']
for grid in ['6x11','20x20','36x36']:
    H={r['metric']:float(r['mean']) for r in S if r['grid']==grid and r['policy']=='hold_initial'}
    D={r['metric']:float(r['mean']) for r in S if r['grid']==grid and r['policy']=='DDQN'}
    lines.append(f"{grid}: 손실률 {H['loss_pct']:.2f}% → {D['loss_pct']:.2f}%, 평균 연속 길이 {H['meanLength_ge2']:.2f} → {D['meanLength_ge2']:.2f}개")
lines+=['','2. 전환 시점에만 현재 위성을 1초 유지, 이후 둘 다 DDQN. 다음 10초의 최대 연속 손실 비교.']
for r in local:
    n=int(r['switchProbes'])
    lines.append(f"{r['grid']}: 총 {n}건, DDQN이 더 짧음 {r['DDQN_shorter']}건 ({100*int(r['DDQN_shorter'])/n:.1f}%), 같음 {r['equalPeak']}건, 더 김 {r['DDQN_longer']}건")
lines+=['','해석: 최초 위성 유지 대비 개선은 적응적 선택의 효과이며 최고 SNR 대비 우수성을 직접 입증하지 않는다.', '전환 진단은 같은 상태와 난수를 쓰는 단일 개입 비교다. 전체 600초 최대 길이가 아니라 다음 10초 최대 길이를 비교한다.', '직전 연속 손실을 포함하며, 끝까지 10초가 남지 않은 전환은 제외한다. 창 끝에서 이어지는 손실은 검열 표시가 있다.', '10초 창은 서로 겹칠 수 있으므로 시점 수를 독립 실험 수로 해석하지 않는다. 미래 결과를 행동 선택에 사용하지 않았다.', '평균 길이/횟수는 2개 이상 연속 손실 구간 기준. 표준편차 막대는 신뢰구간이 아니다.']
(out/'결과해석.txt').write_text('\n'.join(lines),encoding='utf8')
print(json.dumps(result,ensure_ascii=False))
print('\n'.join(lines))
