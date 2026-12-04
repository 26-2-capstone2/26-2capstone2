function R=main_GSL_Final_Diagnostic(mode)
% Default opens saved results, without simulation or image export.
root=fileparts(mfilename('fullpath'));
addpath(fullfile(root,'gsl','final_10x10'),fullfile(root,'gsl','hold_diagnostic_1204'));
setupGSLFinal();out=fullfile(root,'diagnostic_results');
if nargin<1,mode='show';end
assert(any(strcmpi(mode,{'show','run'})));
if strcmpi(mode,'run')
    R=runGSLFinalHoldDiagnostic(root,out);
    verifyGSLHoldBranches(out);
    plotGSLFinalHoldDiagnostic(R);
    plotGSLFinalLossLengths(root,out);
    showGSLFinalDiagnosticTables(R,true);
else
    assert(isfile(fullfile(out,'diagnostic.mat')),'Saved diagnostic missing. Run main_GSL_Final_Diagnostic(''run'') first.');
    S=load(fullfile(out,'diagnostic.mat'),'R');R=S.R;R.outputDir=out;
    files={'full_episode_comparison.fig','switch_counterfactual.fig','mean_vs_max_length.fig','diagnostic_tables.fig'};
    for k=1:numel(files),openfig(fullfile(out,files{k}),'new','visible');end
end
disp(R.localSummary);
end
