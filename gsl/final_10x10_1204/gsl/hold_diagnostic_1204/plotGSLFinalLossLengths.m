function plotGSLFinalLossLengths(root,out)
name=strtrim(fileread(fullfile(root,'results','latest_result.txt')));
T=readtable(fullfile(root,'results',name,'runs.csv'),'TextType','string');
grids=["6x11","20x20","36x36"];policies=["MaxSNR_0dB","DDQN_10x10"];
f=figure('Name','10x10 학습 모델: 평균·최대 연속 손실 길이','Color','w','Position',[60 60 1350 600]);tiledlayout(1,2);
fields={'meanLength_ge2','maxLossRun'};titles={'평균 연속 손실 길이 — 2개 이상 구간','최대 연속 손실 길이 — 실행별 최댓값'};
for j=1:2
    values=zeros(3,2);spread=values;
    for g=1:3
        for p=1:2
            v=T.(fields{j})(T.grid==grids(g)&T.policy==policies(p));values(g,p)=mean(v);spread(g,p)=std(v);
        end
    end
    nexttile;b=bar(values);hold on;b(1).FaceColor=[.2 .43 .72];b(2).FaceColor=[.9 .4 .1];
    for p=1:2
        errorbar(b(p).XEndPoints,values(:,p).',spread(:,p).','.k');
        for g=1:3,text(b(p).XEndPoints(g),values(g,p)+spread(g,p)+.02*max(values+spread,[],'all'),sprintf('%.2f',values(g,p)),'HorizontalAlignment','center');end
    end
    ylim([0 1.18*max(values+spread,[],'all')]);xticks(1:3);xticklabels(grids);grid on;
    set(gca,'FontName','Malgun Gothic');ylabel('패킷 수','FontName','Malgun Gothic');title(titles{j},'FontName','Malgun Gothic');
    legend({'최고 SNR','DDQN: 10x10 학습'},'FontName','Malgun Gothic','Location','best');
end
sgtitle({'정적 위성군 · 감쇠 6 dB · 최고 SNR과 10x10 학습 DDQN 비교','각 회차 지표의 10회 평균 / 검은 선: 회차 간 표준편차 (신뢰구간 아님)'},'FontName','Malgun Gothic');
drawnow;print(f,fullfile(out,'mean_vs_max_length.png'),'-dpng','-r130');savefig(f,fullfile(out,'mean_vs_max_length.fig'));
end
