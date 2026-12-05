from pathlib import Path
import csv,json
root=Path(__file__).resolve().parent
if not (root/'results/latest_result.txt').is_file():root=Path('C:/Users/succe/Desktop/codex/1204_GSL_Final')
out=root/'results'/(root/'results/latest_result.txt').read_text(encoding='utf-8-sig').strip()
with (out/'summary.csv').open(encoding='utf-8-sig',newline='') as f:summary=list(csv.DictReader(f))
rows=[];metrics=['loss_pct','meanLength_ge2','burstCount_ge2','maxLossRun','onTime_pct','handovers']
lines=['10x10 학습 모델의 다른 위성군 적용 결과 (2026-12-04)',
'10x10에서만 100회 학습한 모델 1개를 동결하여 6x11/20x20/36x36에서 각각 10회 평가했다.',
'비교 기준인 최고 SNR/고도각 결과 60회는 기존 결과를 그대로 보존했다.',
'각 평가 환경의 배치/모든 후보 SNR/PER/패킷 난수는 원본과 정확히 일치한다.',
'나머지 환경/보상/학습 알고리즘/초기화 및 학습·평가 시드/전환 규칙은 변경하지 않았다.',
'기존 정적 간격 200/400km, 6dB, 780km, 최소 고도각25도, 600초, 60pps,160B,Toolbox PHY.',
'평균 연속 손실 길이와 발생 횟수는 2개 이상 구간만 집계한다. 최대 길이는 회차별 최댓값 10개의 평균이다.','']
for grid in ['6x11','20x20','36x36']:
    lines.append(grid);values={}
    for policy in ['MaxSNR_0dB','Elevation_4deg','DDQN_10x10']:
        v={r['metric']:float(r['mean']) for r in summary if r['grid']==grid and r['policy']==policy};values[policy]=v
        rows.append({'grid':grid,'policy':policy,**{m:v[m] for m in metrics}})
        lines.append(f"  {policy}: 손실률 {v['loss_pct']:.4f}%, 평균 연속 길이 {v['meanLength_ge2']:.3f}개, 구간 횟수 {v['burstCount_ge2']:.1f}, 최대 길이 {v['maxLossRun']:.1f}개, 기한 내 도착 {v['onTime_pct']:.4f}%, 핸드오버 {v['handovers']:.1f}회")
    a=values['MaxSNR_0dB'];b=values['DDQN_10x10']
    lines.append(f"  DDQN - 최고 SNR: 손실률 {b['loss_pct']-a['loss_pct']:+.4f}%p, 평균 길이 {b['meanLength_ge2']-a['meanLength_ge2']:+.3f}개, 최대 길이 {b['maxLossRun']-a['maxLossRun']:+.1f}개, 핸드오버 {b['handovers']-a['handovers']:+.1f}회")
    lines.append('')
lines+=['판단 범위:',
'이 결과는 학습하지 않은 위성군 크기에 대한 적용 시험이다. 평가 중 재학습하지 않았다.',
'신경망 학습 초기화는 1개이므로 여러 독립 학습 모델의 평균이 아니다.',
'20x20/36x36은 총 위성 수가 달라도 실제 가시 후보 수가 비슷할 수 있다.',
'평균 연속 길이 개선과 최대 연속 길이 개선은 다른 지표이며 하나로 묶어 해석하지 않는다.',
'3600km 공통 영역 또는 2000km 간격을 사용한 실험이 아니다.',
'GS -> 첫 수신 위성까지만 평가한다. ISL 내부 전달은 포함하지 않는다.',
"실행: main_GSL_Final (저장 결과 열기), main_GSL_Final('run') (로컬 전체 자료로 재학습/재평가)."]
(out/'결과해석.txt').write_text('\n'.join(lines),encoding='utf8')
with (out/'comparison_numeric.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
print('\n'.join(lines))
