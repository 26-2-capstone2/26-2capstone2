function root=setupGSLFinal()
module=fileparts(mfilename('fullpath'));code=fileparts(module);root=fileparts(code);
addpath(module,code,fullfile(code,'three_constellations'),fullfile(code,'ddqn_6x11'),fullfile(code,'static_front_1127'),fullfile(code,'static_reward_1128'));
end
