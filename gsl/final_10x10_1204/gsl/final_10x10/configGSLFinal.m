function O=configGSLFinal()
root=setupGSLFinal();O=configGSLStaticReward();
O.baseConfig.numPlanes=10;O.baseConfig.satsPerPlane=10;
O.rewardDefinitions=O.rewardDefinitions(2);O.evaluationQMargins=.02;
O.maxSNRMargin_dB=0;O.includeElevation=true;O.elevationMargin_deg=4;
O.trainingGrid=[10 10];O.evaluationGrids=[6 11;20 20;36 36];
O.sizes=O.trainingGrid; % Keep inherited metadata consistent; runner uses baseConfig.
O.root=root;O.resultRoot=fullfile(root,'results');
assert(O.numEpisodes==100&&numel(O.evaluationSeeds)==10&&isempty(intersect(O.trainingSeeds,O.evaluationSeeds)));
end
