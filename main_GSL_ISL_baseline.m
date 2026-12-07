function T = main_GSL_ISL_baseline(mode)
% Run opens saved graphs immediately. Explicit rerun: main_GSL_ISL_baseline('run').
if nargin<1, mode='show'; end
root=fileparts(mfilename('fullpath'));
addpath(fullfile(root,'gsl'));
T=main_final_integrated_baseline(mode);
end
