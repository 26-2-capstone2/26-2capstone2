function T=showGSLFinalTable(R)
grids=["6x11","20x20","36x36"];policies=["MaxSNR_0dB","Elevation_4deg","DDQN_10x10"];
names=["최고 SNR","최고 고도각","DDQN (10x10 학습)"];T=table();
for grid=grids
    for p=1:3
        A=R.runs(R.runs.grid==grid&R.runs.policy==policies(p),:);
        T=[T;table(grid,names(p),mean(A.loss_pct),mean(A.meanLength_ge2),mean(A.burstCount_ge2),mean(A.maxLossRun),mean(A.onTime_pct),mean(A.handovers), ...
            'VariableNames',{'grid','policy','loss_pct','meanLength_ge2','burstCount_ge2','maxLossRun','onTime_pct','handovers'})]; %#ok<AGROW>
    end
end
writetable(T,fullfile(R.outputDir,'comparison_table.csv'));
f=figure('Name','GSL Final - 10x10 학습 모델 평가 결과표','Color','w','Position',[70 80 1350 450]);
data=cell(height(T),width(T));data(:,1)=cellstr(T.grid);data(:,2)=cellstr(T.policy);
for j=3:width(T),data(:,j)=num2cell(round(T{:,j},3));end
uitable(f,'Data',data,'ColumnName',{'평가 위성군','방식','손실률 [%]','평균 연속 길이','연속 손실 횟수','최대 연속 길이','기한 내 도착 [%]','핸드오버'}, ...
    'RowName',[],'Units','normalized','Position',[.02 .13 .96 .8],'FontName','Malgun Gothic','FontSize',12, ...
    'ColumnWidth',{95,205,115,140,140,140,155,130});
uicontrol(f,'Style','text','Units','normalized','Position',[.02 .02 .96 .08], ...
    'String','모두 10회 평균. 평균 길이·발생 횟수는 2개 이상 손실 구간만 집계. 최대 길이는 회차별 최댓값의 평균.', ...
    'FontName','Malgun Gothic','FontSize',11,'BackgroundColor','w');
savefig(f,fullfile(R.outputDir,'comparison_table.fig'));disp(T);
end
