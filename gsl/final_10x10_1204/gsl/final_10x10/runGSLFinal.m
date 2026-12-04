function R=runGSLFinal(O)
if nargin<1,O=configGSLFinal();end
assert(isfile(fullfile(O.root,'references','baseline_runs.csv'))&&isfile(fullfile(O.root,'references','6x11','environment','repeat_01','environment.mat')), ...
    'Full local reference logs are required for a new run. GitHub includes saved viewers/models/summaries; use the 1204_GSL_Final local archive to rerun.');
out=fullfile(O.resultRoot,char(datetime('now','Format','yyyyMMdd_HHmmss_SSS')));mkdir(out);
save(fullfile(out,'options.mat'),'O');D=O.rewardDefinitions;
agent=GSLTrendDoubleDQN(O);initial=agent.checkpoint();save(fullfile(out,'initial_agent.mat'),'initial');
training=table();steps=0;
for e=1:O.numEpisodes
    env=createStaticRewardEpisode(O,O.trainingSeeds(e),D);losses=[];
    while env.time<600
        S=env.observe();steps=steps+1;
        epsilon=O.epsilonEnd+(O.epsilonStart-O.epsilonEnd)*max(0,1-(steps-1)/O.epsilonDecaySteps);
        j=agent.select(S,epsilon,O.trainingQMargin);[next,r,done]=env.step(S.ids(j));agent.remember(S,j,r,next,done);
        if mod(steps,O.trainEvery)==0,v=agent.learn();if isfinite(v),losses(end+1)=v;end,end %#ok<AGROW>
    end
    edge=diff([false;env.loss;false]);lengths=find(edge==-1)-find(edge==1);maximum=0;if ~isempty(lengths),maximum=max(lengths);end
    training=[training;table(e,O.trainingSeeds(e),epsilon,100*mean(env.loss),maximum,sum(env.handovers),sum(env.studyRewards),mean(losses), ...
        'VariableNames',{'episode','seed','epsilon','loss_pct','maxLossRun','handovers','reward','trainingLoss'})]; %#ok<AGROW>
    writetable(training,fullfile(out,'training_10x10.csv'));
    if mod(e,10)==0||e==100
        checkpoint=agent.checkpoint();save(fullfile(out,sprintf('agent_10x10_%04d.mat',e)),'checkpoint','O','D','-v7.3');
    end
    fprintf('TRAIN 10x10 %d/100 | loss %.3f%% | max %d | HO %d\n',e,training.loss_pct(end),maximum,training.handovers(end));drawnow;
end
assert(steps==60000);frozen=agent.onlineNetwork.Learnables;updates=agent.updateCount;
baseline=readtable(fullfile(O.root,'references','baseline_runs.csv'),'TextType','string');runs=table();checks=table();
for g=1:3
    grid=sprintf('%dx%d',O.evaluationGrids(g,1),O.evaluationGrids(g,2));EOptions=O;
    EOptions.baseConfig.numPlanes=O.evaluationGrids(g,1);EOptions.baseConfig.satsPerPlane=O.evaluationGrids(g,2);
    for rep=1:10
        seed=O.evaluationSeeds(rep);env=createStaticRewardEpisode(EOptions,seed,D);
        reference=load(fullfile(O.root,'references',grid,'environment',sprintf('repeat_%02d',rep),'environment.mat'));
        assert(isequal(env.geometry,reference.G)&&isequal(env.snr,reference.snr)&&isequaln(env.per,reference.per)&&isequal(env.draws,reference.draws),'Environment changed from frozen baselines');
        while env.time<600
            S=env.observe();q=agent.values(S);[~,j]=max(q);old=find(S.features(4,:)>0,1);
            if ~isempty(old)&&q(j)<q(old)+O.evaluationQMargins,j=old;end
            env.step(S.ids(j));
        end
        [P,M,L]=env.results();P.rewardStreak=env.streakSamples;
        P.destinationPlaneIndex=env.geometry.planeIndex(P.destinationSatelliteID);P.destinationSatelliteInPlane=env.geometry.satelliteInPlane(P.destinationSatelliteID);
        target=fullfile(out,grid,'DDQN_10x10',sprintf('repeat_%02d',rep));mkdir(target);
        writetable(P,fullfile(target,'packets.csv'));writetable(M.lossRuns,fullfile(target,'loss_runs.csv'));writetable(L,fullfile(target,'decisions.csv'));
        snr=env.snr;per=env.per;draws=env.draws;G=env.geometry;config=env.config;
        save(fullfile(target,'environment.mat'),'snr','per','draws','G','config','-v7');
        writetable(G.staticSatellites,fullfile(target,'satellites.csv'));
        runs=[runs;finalMetricRow(string(grid),"DDQN_10x10",rep,seed,P,M.lossRuns,sum(env.handovers))]; %#ok<AGROW>
        for policy=["MaxSNR_0dB","Elevation_4deg"]
            src=fullfile(O.root,'references',grid,policy,sprintf('repeat_%02d',rep));B=readtable(fullfile(src,'packets.csv'));BR=readtable(fullfile(src,'loss_runs.csv'));
            BL=readtable(fullfile(src,'decisions.csv'));
            assert(max(abs(B.phyRandomDraw-env.draws))<1e-12); % CSV decimal serialization tolerance
            row=finalMetricRow(string(grid),policy,rep,seed,B,BR,sum(BL.handoverEvent));
            original=baseline(baseline.grid==string(grid)&baseline.policy==policy&baseline.repeat==rep,:);
            assert(height(original)==1&&row.lost==original.lost&&abs(row.loss_pct-original.loss_pct)<1e-10&&row.maxLossRun==original.maxLossRun&&row.handovers==original.handovers);
            runs=[runs;row]; %#ok<AGROW>
        end
        checks=[checks;table(string(grid),rep,seed,height(P),sum(G.isVisible(1,:)),true,true,true,true, ...
            'VariableNames',{'grid','repeat','seed','packets','visibleCandidates','sameGeometry','sameSNR','samePER','samePacketDraws'})]; %#ok<AGROW>
        writetable(runs,fullfile(out,'runs.csv'));writetable(checks,fullfile(out,'pairing_checks.csv'));
        fprintf('EVAL FROZEN 10x10 -> %s %d/10 | loss %.4f%% | mean burst %.3f | max %d | HO %d\n',grid,rep,M.packetLossRatio,runs.meanLength_ge2(end-2),M.maxConsecutiveLoss,sum(env.handovers));drawnow;
        assert(agent.updateCount==updates&&isequal(agent.onlineNetwork.Learnables,frozen));
    end
end
summary=table();metrics={'loss_pct','onTime_pct','meanLength_ge2','burstCount_ge2','maxLossRun','handovers'};
for grid=unique(runs.grid,'stable').'
    for policy=["MaxSNR_0dB","Elevation_4deg","DDQN_10x10"]
        T=runs(runs.grid==grid&runs.policy==policy,:);
        for j=1:numel(metrics)
            v=T.(metrics{j});summary=[summary;table(grid,policy,string(metrics{j}),numel(v),mean(v),std(v),min(v),max(v), ...
                'VariableNames',{'grid','policy','metric','n','mean','std','min','max'})]; %#ok<AGROW>
        end
    end
end
comparison=table();
for grid=unique(runs.grid,'stable').'
    for policy=["MaxSNR_0dB","Elevation_4deg"]
        A=runs(runs.grid==grid&runs.policy==policy,:);B=runs(runs.grid==grid&runs.policy=="DDQN_10x10",:);assert(isequal(A.seed,B.seed));
        for j=1:numel(metrics)
            a=A.(metrics{j});b=B.(metrics{j});delta=b-a;half=2.26215716274099*std(delta)/sqrt(10);
            comparison=[comparison;table(grid,policy,string(metrics{j}),mean(a),mean(b),mean(delta),mean(delta)-half,mean(delta)+half, ...
                'VariableNames',{'grid','baseline','metric','baselineMean','DDQNMean','DDQNMinusBaseline','pairedLower95','pairedUpper95'})]; %#ok<AGROW>
        end
    end
end
writetable(summary,fullfile(out,'summary.csv'));writetable(comparison,fullfile(out,'comparison.csv'));
R=struct('outputDir',out,'options',O,'training',training,'runs',runs,'summary',summary,'comparison',comparison,'checks',checks);
save(fullfile(out,'study.mat'),'R','-v7.3');[~,name]=fileparts(out);fid=fopen(fullfile(O.resultRoot,'latest_result.txt'),'w');fprintf(fid,'%s',name);fclose(fid);
fprintf('FINAL COMPLETE: one 10x10 model, 100 episodes, 30 frozen evaluations, 60 unchanged baseline references. %s\n',out);
end
function row=finalMetricRow(grid,policy,rep,seed,P,lossRuns,ho)
multi=lossRuns.length_packets(lossRuns.length_packets>=2);average=NaN;if ~isempty(multi),average=mean(multi);end
generated=height(P);lost=sum(P.lost);received=sum(P.received);maxRun=max(lossRuns.length_packets);
assert(sum(lossRuns.length_packets)==lost&&all(P.lost==P.phy_loss+P.handover_loss+P.outage_loss)&&~any(P.outcome_pending));
assert(sum(P.handover_loss)==6*ho);
row=table(grid,policy,rep,seed,generated,received,lost,100*lost/generated,100*sum(P.onTime)/generated,average,numel(multi),maxRun,ho, ...
    sum(P.phy_loss),sum(P.handover_loss),sum(P.outage_loss), ...
    'VariableNames',{'grid','policy','repeat','seed','generated','received','lost','loss_pct','onTime_pct','meanLength_ge2','burstCount_ge2','maxLossRun','handovers','phyLoss','handoverLoss','outageLoss'});
end
