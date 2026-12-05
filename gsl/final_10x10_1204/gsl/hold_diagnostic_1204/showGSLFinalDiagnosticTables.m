function showGSLFinalDiagnosticTables(R,saveOutput)
if nargin<2,saveOutput=false;end
grids=["6x11","20x20","36x36"];rows=cell(3,3);A=table();
for g=1:3
    H=R.runs(R.runs.grid==grids(g)&R.runs.policy=="hold_initial",:);
    D=R.runs(R.runs.grid==grids(g)&R.runs.policy=="DDQN",:);
    rows(g,:)={char(grids(g)),sprintf('%.2f%% → %.2f%%',mean(H.loss_pct),mean(D.loss_pct)),sprintf('%.2f → %.2f개',mean(H.meanLength_ge2),mean(D.meanLength_ge2))};
    A=[A;table(grids(g),mean(H.loss_pct),mean(D.loss_pct),mean(H.meanLength_ge2),mean(D.meanLength_ge2), ...
        'VariableNames',{'grid','hold_loss_pct','DDQN_loss_pct','hold_mean_length','DDQN_mean_length'})]; %#ok<AGROW>
end
T=R.localSummary;rows2=[cellstr(T.grid),num2cell(T.DDQN_shorter),num2cell(T.equalPeak),num2cell(T.DDQN_longer)];
f=figure('Name','10x10 학습 DDQN: 유지 진단 결과표','Color','w','Position',[90 90 1350 650]);
uicontrol(f,'Style','text','Units','normalized','Position',[.02 .88 .96 .08],'String','① 처음 선택한 위성을 600초 유지 vs DDQN — 위성군별 10회 평균','FontName','Malgun Gothic','FontSize',15,'BackgroundColor','w');
uitable(f,'Data',rows,'ColumnName',{'위성군','유지 손실률 → DDQN','유지 평균 연속 길이 → DDQN'},'RowName',[],'Units','normalized','Position',[.04 .57 .92 .28],'FontName','Malgun Gothic','FontSize',14,'ColumnWidth',{180 440 480});
uicontrol(f,'Style','text','Units','normalized','Position',[.02 .43 .96 .08],'String','② 전환 시점에만 1초 강제 유지 — 이후 10초의 최대 연속 손실 비교','FontName','Malgun Gothic','FontSize',15,'BackgroundColor','w');
uitable(f,'Data',rows2,'ColumnName',{'위성군','DDQN 전환이 더 짧음','같음','DDQN 전환이 더 김'},'RowName',[],'Units','normalized','Position',[.04 .12 .92 .28],'FontName','Malgun Gothic','FontSize',14,'ColumnWidth',{180 360 240 360});
uicontrol(f,'Style','text','Units','normalized','Position',[.03 .01 .94 .08],'String','10x10에서만 100회 학습 · 진단 중 학습 없음 · 2개 이상 구간의 평균 길이 · 10초 창이 겹치므로 독립 표본이 아님','FontName','Malgun Gothic','FontSize',11,'BackgroundColor','w');
if saveOutput
    writetable(A,fullfile(R.outputDir,'hold_vs_DDQN_table.csv'));savefig(f,fullfile(R.outputDir,'diagnostic_tables.fig'));
    tableImage(rows,{'위성군','유지 손실률 → DDQN','유지 평균 길이 → DDQN'},fullfile(R.outputDir,'hold_table.png'));
    tableImage(rows2,{'위성군','DDQN 전환이 더 짧음','같음','DDQN 전환이 더 김'},fullfile(R.outputDir,'switch_table.png'));
end
end
function tableImage(rows,headers,path)
f=figure('Visible','off','Color',[.1 .1 .1],'Position',[100 100 1350 330],'InvertHardcopy','off');
ax=axes(f,'Position',[0 0 1 1],'Color',[.1 .1 .1]);axis(ax,[0 1 0 1]);axis(ax,'off');hold(ax,'on');
if numel(headers)==3,x=[.03 .40 .73];else,x=[.03 .33 .60 .76];end
for c=1:numel(headers),text(ax,x(c),.86,headers{c},'Color','w','FontName','Malgun Gothic','FontSize',16,'FontWeight','bold','Interpreter','none');end
plot(ax,[.02 .98],[.75 .75],'Color',[.35 .35 .35]);
for r=1:3
    y=.64-(r-1)*.22;
    for c=1:numel(headers)
        value=rows{r,c};if isnumeric(value),value=sprintf('%d건',value);end
        text(ax,x(c),y,value,'Color','w','FontName','Malgun Gothic','FontSize',16,'Interpreter','none');
    end
    if r<3,plot(ax,[.02 .98],[y-.10 y-.10],'Color',[.2 .2 .2]);end
end
print(f,path,'-dpng','-r130');close(f);
end
