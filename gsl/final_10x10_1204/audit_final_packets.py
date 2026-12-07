from pathlib import Path
import csv,json,math,statistics,hashlib
root=Path(__file__).resolve().parent
if not (root/'results/latest_result.txt').is_file():root=Path('C:/Users/succe/Desktop/codex/1204_GSL_Final')
out=root/'results'/(root/'results/latest_result.txt').read_text(encoding='utf-8-sig').strip()
def read(p):
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
runs=read(out/'runs.csv');assert len(runs)==90
assert len(read(out/'training_10x10.csv'))==100
records=0
for run in runs:
    grid=run['grid'];policy=run['policy'];rep=int(run['repeat'])
    folder=out/grid/policy/f'repeat_{rep:02}' if policy=='DDQN_10x10' else root/'references'/grid/policy/f'repeat_{rep:02}'
    n=lost=received=on_time=phy=ho=outage=0;lengths=[];streak=0
    with (folder/'packets.csv').open(encoding='utf-8-sig',newline='') as f:
        for p in csv.DictReader(f):
            num=lambda key:float(p[key])
            n+=1;assert int(p['packetID'])==n
            lost_i=int(num('lost'));rx_i=int(num('received'));ho_i=int(num('handover_loss'));out_i=int(num('outage_loss'));phy_i=int(num('phy_loss'))
            assert rx_i+lost_i==1 and num('outcome_pending')==0
            assert lost_i==ho_i+out_i+phy_i
            expected_phy=int(num('phyRandomDraw')<num('phyPER')) if not(ho_i or out_i) else 0
            assert phy_i==expected_phy
            assert int(num('onTime'))+int(num('late'))==rx_i
            if lost_i:streak+=1
            elif streak:lengths.append(streak);streak=0
            lost+=lost_i;received+=rx_i;on_time+=int(num('onTime'));phy+=phy_i;ho+=ho_i;outage+=out_i
    if streak:lengths.append(streak)
    assert n==int(run['generated'])==36000 and lost==int(run['lost']) and received==int(run['received'])
    assert phy==int(run['phyLoss']) and ho==int(run['handoverLoss']) and outage==int(run['outageLoss'])
    assert ho==6*int(run['handovers'])
    assert math.isclose(100*lost/n,float(run['loss_pct']),abs_tol=1e-10)
    assert math.isclose(100*on_time/n,float(run['onTime_pct']),abs_tol=1e-10)
    multi=[x for x in lengths if x>=2]
    assert len(multi)==int(run['burstCount_ge2']) and max(lengths)==int(run['maxLossRun'])
    assert math.isclose(statistics.mean(multi),float(run['meanLength_ge2']),abs_tol=1e-10)
    exported=[int(float(x['length_packets'])) for x in read(folder/'loss_runs.csv')]
    assert exported==lengths
    records+=n
for row in read(root/'original_code_hashes.csv'):
    actual=hashlib.sha256((root/row['path']).read_bytes()).hexdigest();assert actual==row['sha256'].lower()
result={'status':'PASS','training_grid':'10x10','training_episodes':100,'frozen_evaluation_grids':['6x11','20x20','36x36'],'evaluation_runs':30,'unchanged_baseline_runs':60,'packet_rows':records,'loss_run_threshold':2,'no_engine_changes':True}
(out/'packet_verification.json').write_text(json.dumps(result,indent=2),encoding='utf8');print(json.dumps(result))
