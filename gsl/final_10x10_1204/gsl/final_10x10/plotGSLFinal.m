function plotGSLFinal(R)
grids=["6x11","20x20","36x36"];policies=["MaxSNR_0dB","Elevation_4deg","DDQN_10x10"];
fields={'loss_pct','meanLength_ge2','maxLossRun','handovers','burstCount_ge2','onTime_pct'};
labels={'패킷 손실률 [%]','평균 연속 손실 길이 [패킷, 2개 이상]','최대 연속 손실 길이 [패킷]','핸드오버 횟수','연속 손실 발생 횟수 [2개 이상]','기한 내 도착률 [%]'};
for focus=0:1
    p=policies;names={'최고 SNR','최고 고도각','DDQN: 10x10 학습'};
    if focus,p=policies([1 3]);names=names([1 3]);end
    f=figure('Name','GSL Final: train 10x10, evaluate unseen grids','Color','w','Position',[40 40 1450 900]);tiledlayout(2,3,'TileSpacing','compact');
    for j=1:6
        values=zeros(3,numel(p));spread=values;
        for g=1:3
            for k=1:numel(p)
                T=R.summary(R.summary.grid==grids(g)&R.summary.policy==p(k)&R.summary.metric==string(fields{j}),:);
                values(g,k)=T.mean;spread(g,k)=T.std;
            end
        end
        nexttile;b=bar(values);hold on;
        for k=1:numel(p)
            if p(k)=="DDQN_10x10",b(k).FaceColor=[.9 .4 .1];elseif p(k)=="MaxSNR_0dB",b(k).FaceColor=[.2 .43 .72];else,b(k).FaceColor=[.55 .55 .55];end
            errorbar(b(k).XEndPoints,values(:,k).',spread(:,k).','.k');
        end
        set(gca,'FontName','Malgun Gothic');grid on;xticks(1:3);xticklabels(grids);ylabel(labels{j},'FontName','Malgun Gothic');
        if j==1,legend(names,'Location','best','FontName','Malgun Gothic');end
    end
    sgtitle({'10x10에서만 100회 학습한 동일 DDQN 모델 → 6x11 / 20x20 / 36x36 평가', ...
        '각 환경 동일 평가 시드 10개 · 평가 중 학습 없음 · 600초 · 6dB · 간격 200/400km · 오차막대: 표준편차'},'FontName','Malgun Gothic');
    file='all_policies';if focus,file='DDQN_vs_MaxSNR';end
    exportgraphics(f,fullfile(R.outputDir,[file '.png']),'Resolution',150);savefig(f,fullfile(R.outputDir,[file '.fig']));
end
end
