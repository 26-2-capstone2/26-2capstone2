function verifyGSLFinalSetup()
O=configGSLFinal();assert(isequal(O.trainingGrid,[10 10]));
assert(O.baseConfig.gridCrossSpacing_m==200e3&&O.baseConfig.gridAlongSpacing_m==400e3&&O.baseConfig.duration_s==600);
checks=table();
for k=1:3
    grid=sprintf('%dx%d',O.evaluationGrids(k,1),O.evaluationGrids(k,2));V=O;
    V.baseConfig.numPlanes=O.evaluationGrids(k,1);V.baseConfig.satsPerPlane=O.evaluationGrids(k,2);
    for rep=1:10
        env=createStaticRewardEpisode(V,O.evaluationSeeds(rep),O.rewardDefinitions);
        saved=load(fullfile(O.root,'references',grid,'environment',sprintf('repeat_%02d',rep),'environment.mat'));
        assert(isequal(env.geometry,saved.G)&&isequal(env.snr,saved.snr)&&isequaln(env.per,saved.per)&&isequal(env.draws,saved.draws));
        checks=[checks;table(string(grid),rep,sum(env.geometry.isVisible(1,:)),true,'VariableNames',{'grid','repeat','visibleCandidates','identicalReference'})]; %#ok<AGROW>
    end
end
writetable(checks,fullfile(O.root,'environment_preflight.csv'));
fprintf('PREFLIGHT PASS: all 30 environments exactly match frozen baseline geometry/SNR/PER/draws\n');
end
