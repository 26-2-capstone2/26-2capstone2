
function R = run_final_gsl(numPlanes, satsPerPlane, seed)

% Final frozen GSL evaluation for GSL-ISL integration.
% STEP 42-6-3
%
% Training grid: 10x10
% Evaluation grids: 6x11, 20x20, 36x36
% Duration: 600 seconds
% Packet rate: 60 packets/second
% No additional training.

%% 1. Default arguments

if nargin < 1
    numPlanes = 6;
end

if nargin < 2
    satsPerPlane = 11;
end

if nargin < 3
    seed = 20282001;
end

supportedGrids = [
    6 11
    20 20
    36 36
];

assert(ismember( ...
    [numPlanes satsPerPlane], ...
    supportedGrids, 'rows'), ...
    'Unsupported evaluation grid.');

gridName = sprintf( ...
    '%dx%d', numPlanes, satsPerPlane);

totalSatellites = ...
    numPlanes * satsPerPlane;

fprintf('\n');
fprintf('========================================\n');
fprintf('FINAL FROZEN GSL EVALUATION\n');
fprintf('========================================\n');
fprintf('Training grid: 10x10\n');
fprintf('Evaluation grid: %s\n', gridName);
fprintf('Evaluation seed: %d\n', seed);


%% 2. Resolve project directories

gslDir = fileparts(mfilename('fullpath'));

projectDir = fileparts(gslDir);

finalRoot = fullfile( ...
    gslDir, 'final_10x10_1204');

integrationDir = fullfile( ...
    projectDir, 'gsl_isl_integration');

modelDir = fullfile( ...
    finalRoot, ...
    'results', ...
    '20261204_162135_375');

modelFile = fullfile( ...
    modelDir, ...
    'agent_10x10_0100.mat');

runsFile = fullfile( ...
    modelDir, 'runs.csv');

assert(isfolder(finalRoot), ...
    'Final GSL directory not found.');

assert(isfile(modelFile), ...
    'Final GSL checkpoint not found.');

assert(isfile(runsFile), ...
    'Final GSL runs.csv not found.');


%% 3. Resolve final GSL code paths

fprintf('\n[STEP 1/8] Setting final GSL paths...\n');

setupFiles = dir(fullfile( ...
    finalRoot, '**', 'setupGSLFinal.m'));

assert(numel(setupFiles) == 1, ...
    'Expected exactly one setupGSLFinal.m.');

previousPath = path;

pathCleanup = onCleanup( ...
    @() path(previousPath));

addpath(setupFiles(1).folder, '-begin');

setupGSLFinal();

requiredFunctions = {
    'setupGSLFinal'
    'configGSLStaticReward'
    'createStaticRewardEpisode'
    'GSLTrendDoubleDQN'
    'GSLSelectionEpisode'
    'configGSL'
};

for i = 1:numel(requiredFunctions)

    name = requiredFunctions{i};

    resolved = which(name);

    assert(~isempty(resolved), ...
        'Required function not found: %s', name);

    assert(startsWith( ...
        string(resolved), ...
        string([finalRoot filesep]), ...
        'IgnoreCase', ispc), ...
        'Unexpected GSL path: %s', resolved);

    fprintf('%s\n', resolved);

end

fprintf('Final GSL path validation: PASS\n');


%% 4. Load final pretrained model

fprintf('\n[STEP 2/8] Loading checkpoint...\n');

A = load( ...
    modelFile, ...
    'checkpoint', ...
    'O', ...
    'D');

assert(isfield(A, 'checkpoint'));
assert(isfield(A, 'O'));
assert(isfield(A, 'D'));

O = A.O;
D = A.D;

assert(O.baseConfig.numPlanes == 10);
assert(O.baseConfig.satsPerPlane == 10);

assert(O.numEpisodes == 100);

assert(strcmp(D.name, 'quadratic'));

assert(isscalar(O.evaluationQMargins));

margin = O.evaluationQMargins;

assert(abs(margin - 0.02) < 1e-12);

assert(ismember(seed, O.evaluationSeeds));

assert(isempty(intersect( ...
    O.trainingSeeds, ...
    O.evaluationSeeds)));

fprintf('Checkpoint: %s\n', modelFile);
fprintf('Training grid validation: PASS\n');
fprintf('Checkpoint configuration: PASS\n');


%% 5. Configure evaluation environment

fprintf('\n[STEP 3/8] Configuring environment...\n');

% Preserve training configuration for agent restoration.

trainingOptions = O;

% Change only evaluation constellation size.

O.baseConfig.numPlanes = numPlanes;

O.baseConfig.satsPerPlane = satsPerPlane;

% Resolve the PHY curve on the local computer.

originalCurveFile = ...
    O.baseConfig.phyToolboxCurveFile;

[~, curveName, curveExt] = ...
    fileparts(originalCurveFile);

curveFilename = [curveName curveExt];

curveFiles = dir(fullfile( ...
    finalRoot, '**', curveFilename));

if numel(curveFiles) == 1

    localCurveFile = fullfile( ...
        curveFiles(1).folder, ...
        curveFiles(1).name);

elseif isempty(curveFiles)

    localCurveFile = fullfile( ...
        gslDir, ...
        'phy_toolbox', ...
        curveFilename);

else

    error('Multiple final PHY curve files found.');

end

assert(isfile(localCurveFile), ...
    'Local PHY curve file not found.');

O.baseConfig.phyToolboxCurveFile = ...
    localCurveFile;

C = O.baseConfig;

assert(C.duration_s == 600);
assert(C.packetRate_pps == 60);
assert(C.packetSize_bytes == 160);

assert(C.gridCrossSpacing_m == 200e3);
assert(C.gridAlongSpacing_m == 400e3);

assert(strcmp( ...
    C.constellationType, ...
    'static_front_grid'));

assert(abs( ...
    O.environmentLoss_dB - 6) < 1e-12);

T = readtable(localCurveFile);

requiredColumns = {
    'ebNo_dB'
    'PER'
    'CWER'
    'PER_lower95'
    'PER_upper95'
};

assert(all(ismember( ...
    requiredColumns, ...
    T.Properties.VariableNames)));

assert(height(T) == 42);

assert(all(isfinite(T.PER)));

assert(all(T.PER >= 0 & T.PER <= 1));

assert(all(diff(T.ebNo_dB) > 0));

fprintf('PHY curve: %s\n', localCurveFile);
fprintf('Duration: %d seconds\n', C.duration_s);
fprintf('Packet rate: %d pps\n', C.packetRate_pps);
fprintf('Q margin: %.4f\n', margin);

fprintf('Evaluation configuration: PASS\n');


%% 6. Restore frozen DDQN agent

fprintf('\n[STEP 4/8] Restoring DDQN...\n');

agent = GSLTrendDoubleDQN(trainingOptions);

agent.restore(A.checkpoint);

updateCountBefore = agent.updateCount;

onlineBefore = ...
    agent.onlineNetwork.Learnables;

targetBefore = ...
    agent.targetNetwork.Learnables;

assert(updateCountBefore > 0);

assert(updateCountBefore == ...
    A.checkpoint.updateCount);

fprintf('Training updates: %d\n', ...
    updateCountBefore);

fprintf('Frozen agent restoration: PASS\n');


%% 7. Create evaluation environment

fprintf('\n[STEP 5/8] Creating environment...\n');

env = createStaticRewardEpisode( ...
    O, seed, D);

G = env.geometry;

assert(numel(G.planeIndex) == ...
    totalSatellites);

assert(numel(G.satelliteInPlane) == ...
    totalSatellites);

expectedID = ...
    G.planeIndex * satsPerPlane ...
    + G.satelliteInPlane + 1;

assert(isequal( ...
    expectedID(:), ...
    (1:totalSatellites).'));

fprintf('Satellites: %d\n', totalSatellites);

fprintf('Satellite ID mapping: PASS\n');


%% 8. Execute frozen GSL evaluation

fprintf('\n[STEP 6/8] Running frozen GSL...\n');

timer = tic;

while env.time < C.duration_s

    S = env.observe();

    q = agent.values(S);

    assert(numel(q) == numel(S.ids));

    assert(all(isfinite(q(:))));

    [~, j] = max(q);

    old = find( ...
        S.features(4,:) > 0, 1);

    if ~isempty(old) && ...
            q(j) < q(old) + margin

        j = old;

    end

    env.step(S.ids(j));

    if mod(env.time, 100) == 0

        fprintf( ...
            'GSL evaluation: %d / %d s\n', ...
            env.time, ...
            C.duration_s);

    end

end

elapsedSeconds = toc(timer);

assert(agent.updateCount == ...
    updateCountBefore);

assert(isequal( ...
    agent.onlineNetwork.Learnables, ...
    onlineBefore));

assert(isequal( ...
    agent.targetNetwork.Learnables, ...
    targetBefore));

fprintf('Frozen online network: PASS\n');
fprintf('Frozen target network: PASS\n');
fprintf('No additional training: PASS\n');

[P, M, L] = env.results();

P.rewardStreak = env.streakSamples;

P.destinationPlaneIndex = ...
    G.planeIndex(P.destinationSatelliteID);

P.destinationSatelliteInPlane = ...
    G.satelliteInPlane(P.destinationSatelliteID);

generated = height(P);

received = sum(P.received);

lost = sum(P.lost);

assert(generated == 36000);

assert(generated == received + lost);

assert(~any(P.outcome_pending));

assert(all( ...
    P.lost == ...
    P.phy_loss + ...
    P.handover_loss + ...
    P.outage_loss));

handovers = sum(env.handovers);

assert(sum(P.handover_loss) == ...
    6 * handovers);

lossLengths = ...
    M.lossRuns.length_packets;

assert(sum(lossLengths) == lost);

multi = lossLengths(lossLengths >= 2);

meanBurst = NaN;

if ~isempty(multi)
    meanBurst = mean(multi);
end

maxLossRun = 0;

if ~isempty(lossLengths)
    maxLossRun = max(lossLengths);
end

fprintf('GSL packet accounting: PASS\n');


%% 9. Compare original final GSL results

fprintf('\n[STEP 7/8] Comparing final GSL results...\n');

originalRuns = readtable( ...
    runsFile, ...
    'TextType', 'string');

mask = ...
    originalRuns.grid == string(gridName) ...
    & originalRuns.policy == "DDQN_10x10" ...
    & originalRuns.seed == seed;

assert(sum(mask) == 1, ...
    'Matching final GSL reference not found.');

reference = originalRuns(mask,:);

metric = [
    "Generated packets"
    "Received packets"
    "Lost packets"
    "Packet loss ratio (%)"
    "On-time delivery (%)"
    "Mean burst length >=2"
    "Burst count >=2"
    "Maximum consecutive loss"
    "Handovers"
    "PHY loss"
    "Handover loss"
    "Outage loss"
];

original = [
    reference.generated
    reference.received
    reference.lost
    reference.loss_pct
    reference.onTime_pct
    reference.meanLength_ge2
    reference.burstCount_ge2
    reference.maxLossRun
    reference.handovers
    reference.phyLoss
    reference.handoverLoss
    reference.outageLoss
];

restored = [
    generated
    received
    lost
    100 * lost / generated
    100 * sum(P.onTime) / generated
    meanBurst
    numel(multi)
    maxLossRun
    handovers
    sum(P.phy_loss)
    sum(P.handover_loss)
    sum(P.outage_loss)
];

difference = abs(original - restored);

passed = difference < 1e-8;

passed = passed | ...
    (isnan(original) & isnan(restored));

comparison = table( ...
    metric, ...
    original, ...
    restored, ...
    difference, ...
    passed);

disp(comparison);

assert(all(passed), ...
    'Final GSL reference comparison failed.');

fprintf('Final GSL reference comparison: PASS\n');


%% 10. Construct common packet interface

fprintf('\n[STEP 8/8] Exporting GSL packets...\n');

receivedPackets = P(P.received == 1,:);

packet_id = ...
    receivedPackets.packetID;

generation_time_s = ...
    receivedPackets.generationTime_s;

isl_entry_time_s = ...
    receivedPackets.arrivalTime_s;

source_sat_id = ...
    receivedPackets.destinationSatelliteID;

p_zero_based = ...
    G.planeIndex(source_sat_id);

s_zero_based = ...
    G.satelliteInPlane(source_sat_id);

packet_size_bytes = repmat( ...
    C.packetSize_bytes, ...
    height(receivedPackets), 1);

gsl_on_time = ...
    double(receivedPackets.onTime);

gsl_delay_ms = ...
    receivedPackets.latency_ms;

commonPackets = table( ...
    packet_id(:), ...
    generation_time_s(:), ...
    isl_entry_time_s(:), ...
    source_sat_id(:), ...
    p_zero_based(:), ...
    s_zero_based(:), ...
    packet_size_bytes(:), ...
    gsl_on_time(:), ...
    gsl_delay_ms(:), ...
    'VariableNames', {
        'packet_id'
        'generation_time_s'
        'isl_entry_time_s'
        'source_sat_id'
        'p_zero_based'
        's_zero_based'
        'packet_size_bytes'
        'gsl_on_time'
        'gsl_delay_ms'
    });

commonPackets = sortrows( ...
    commonPackets, 'packet_id');

assert(height(commonPackets) == received);

assert(width(commonPackets) == 9);

assert(numel(unique( ...
    commonPackets.packet_id)) == received);

assert(all( ...
    commonPackets.source_sat_id == ...
    commonPackets.p_zero_based ...
    * satsPerPlane ...
    + commonPackets.s_zero_based + 1));

assert(all( ...
    commonPackets.isl_entry_time_s >= ...
    commonPackets.generation_time_s));

calculatedDelay = 1000 * ( ...
    commonPackets.isl_entry_time_s ...
    - commonPackets.generation_time_s);

assert(all(abs( ...
    calculatedDelay ...
    - commonPackets.gsl_delay_ms) < 1e-6));

fprintf('Common packet interface: PASS\n');


%% 11. Save evaluation results

timestamp = char(datetime( ...
    'now', ...
    'Format', 'yyyyMMdd_HHmmss_SSS'));

runName = sprintf( ...
    'final_gsl_%s_%d_%s', ...
    gridName, seed, timestamp);

runDir = fullfile( ...
    integrationDir, ...
    'results', ...
    runName);

mkdir(runDir);

writetable(P, fullfile( ...
    runDir, 'gsl_all_packets.csv'));

writetable(commonPackets, fullfile( ...
    runDir, 'common_packets.csv'));

writetable(M.lossRuns, fullfile( ...
    runDir, 'gsl_loss_runs.csv'));

writetable(L, fullfile( ...
    runDir, 'gsl_decisions.csv'));

writetable(comparison, fullfile( ...
    runDir, 'gsl_reference_comparison.csv'));

writetable(G.staticSatellites, fullfile( ...
    runDir, 'satellites.csv'));


%% 12. Return integration result

R = struct();

R.grid = gridName;

R.numPlanes = numPlanes;

R.satsPerPlane = satsPerPlane;

R.seed = seed;

R.trainingGrid = [10 10];

R.checkpointFile = modelFile;

R.outputDir = runDir;

R.commonPacketFile = fullfile( ...
    runDir, 'common_packets.csv');

R.generatedPackets = generated;

R.receivedPackets = received;

R.lostPackets = lost;

R.packetLossRatio_pct = ...
    100 * lost / generated;

R.onTimeDelivery_pct = ...
    100 * sum(P.onTime) / generated;

R.handovers = handovers;

R.maxLossRun = maxLossRun;

R.updateCountBefore = updateCountBefore;

R.updateCountAfter = agent.updateCount;

R.elapsedSeconds = elapsedSeconds;

R.referenceComparison = comparison;

R.gslMetrics = M;

R.config = C;

save(fullfile( ...
    runDir, 'gsl_result.mat'), ...
    'R', '-v7.3');


%% 13. Final summary

fprintf('\n');
fprintf('========================================\n');
fprintf('FINAL GSL RESULT\n');
fprintf('========================================\n');

fprintf('Grid: %s\n', gridName);
fprintf('Generated: %d\n', generated);
fprintf('Received: %d\n', received);
fprintf('Lost: %d\n', lost);

fprintf('GSL PLR: %.6f %%\n', ...
    R.packetLossRatio_pct);

fprintf('Handovers: %d\n', handovers);

fprintf('Maximum loss run: %d\n', ...
    maxLossRun);

fprintf('Reference metrics: %d / %d PASS\n', ...
    sum(passed), numel(passed));

fprintf('Common packets: %d\n', ...
    height(commonPackets));

fprintf('Elapsed: %.3f seconds\n', ...
    elapsedSeconds);

fprintf('Output: %s\n', runDir);

fprintf('\nFINAL GSL VERIFICATION: PASS\n');

end
