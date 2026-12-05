function T = main_final_integrated_baseline(mode)
% Highest-SNR GSL + real DRA ISL, same final integration environment.
% Default: view cached results, no simulation or graphics export.
% 'run': 600 continuous seconds on each grid, resume validated ISL results.
if nargin<1, mode='show'; end
assert(ismember(string(mode),["show","run"]),'Mode must be show or run');
root=fileparts(fileparts(mfilename('fullpath')));
script=fullfile(root,'gsl_isl_integration','run_final_integrated_baseline.py');
if strcmpi(mode,'run')
    for g=[6 20 36;11 20 36]
        run_final_gsl_baseline(g(1),g(2),20282001);
    end
    python=getenv('GSL_ISL_PYTHON');
    if isempty(python)
        candidate=fullfile(getenv('LOCALAPPDATA'),'Programs','Python','Python313','python.exe');
        if isfile(candidate), python=candidate; else, python='python'; end
    end
    [status,output]=system(sprintf('"%s" -u "%s"',python,script),'-echo');
    assert(status==0,'Baseline integration failed: %s',output);
end
result=fullfile(root,'gsl_isl_integration','results','final_integrated_baseline','baseline_summary.csv');
assert(isfile(result),'No saved result yet. Use main_GSL_ISL_baseline(''run'') first.');
T=readtable(result,'TextType','string');
names={'e2e_burst_count_ge3','e2e_mean_burst_ge3','e2e_max_consecutive_loss','e2e_delivery_rate_pct'};
titles={'연속 손실 발생 횟수 (3개 이상)','평균 연속 손실 길이 (3개 이상)','최대 연속 손실 개수','기한 내 도착률 (%)'};
figure('Name','Highest SNR GSL + DRA ISL baseline','Color','w','Position',[100 100 1200 750]);
tiledlayout(2,2,'TileSpacing','compact');
for k=1:4
    nexttile; y=T.(names{k}); bar(y,'FaceColor',[.18 .38 .66]);
    xticks(1:height(T));xticklabels(T.grid);title(titles{k});grid on;
    ylim([0 max(1,max(y)*1.2)]);
    text((1:height(T)).',y,string(round(y,2)),'HorizontalAlignment','center','VerticalAlignment','bottom');
end
sgtitle({'최고 SNR GSL + DRA ISL | 600초 · 60 packets/s · 감쇠 6 dB', ...
    '위성군별 1회 평가 · GSL seed 20282001 / ISL seed 1 · high background'});
displayTable=T(:,[{'grid'},names]);disp(displayTable);
figure('Name','GSL ISL baseline result table','Color','w','Position',[150 150 1100 300]);
data=[cellstr(T.grid),num2cell(T{:,names})];
uitable('Data',data,'ColumnName',[{'위성군'},titles],'Units','normalized', ...
    'Position',[.02 .17 .96 .76],'ColumnWidth',{100 200 240 200 180});
uicontrol('Style','text','Units','normalized','Position',[.02 .02 .96 .12], ...
    'String','성공 = GSL 수신 및 ISL 기한 내 도착. 별도 E2E Deadline 없음. 단일 시드 결과이며 통계적 유의성을 뜻하지 않음.');
end
