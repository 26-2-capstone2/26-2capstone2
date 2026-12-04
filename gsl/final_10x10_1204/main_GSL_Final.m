function R=main_GSL_Final(mode)
% Default opens saved 10x10-trained transfer evaluation, no retraining.
root=fileparts(mfilename('fullpath'));addpath(fullfile(root,'gsl','final_10x10'));
setupGSLFinal();O=configGSLFinal();if nargin<1,mode='show';end
assert(any(strcmpi(mode,{'show','run'})));
latest=fullfile(O.resultRoot,'latest_result.txt');
if strcmpi(mode,'run')||~isfile(latest)
    R=runGSLFinal(O);
else
    saved=strtrim(fileread(latest));[~,name]=fileparts(saved);folder=fullfile(O.resultRoot,name);
    S=load(fullfile(folder,'study.mat'),'R');R=S.R;R.outputDir=folder;R.options.root=root;R.options.resultRoot=O.resultRoot;
end
plotGSLFinal(R);showGSLFinalTable(R);
end
