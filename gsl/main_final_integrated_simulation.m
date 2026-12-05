
function R = main_final_integrated_simulation( ...
    numPlanes, satsPerPlane, varargin)
% MAIN_FINAL_INTEGRATED_SIMULATION
%
% Final MATLAB-Python GSL-ISL integration.
%
% Supported grids:
%   6x11, 20x20, 36x36
%
% Modes:
%   run    : Execute complete simulation.
%   resume : Reuse GSL and optionally adapted model.
%   show   : Display existing verified E2E results.
%
% No additional E2E deadline is introduced.
% Java-free adapted model path validation.

%% 1. Default input

if nargin < 1 || isempty(numPlanes)
    numPlanes = 6;
end

if nargin < 2 || isempty(satsPerPlane)
    satsPerPlane = 11;
end

supportedGrids = [
     6 11
    20 20
    36 36
];

assert( ...
    ismember( ...
        [numPlanes, satsPerPlane], ...
        supportedGrids, 'rows'), ...
    'Unsupported constellation grid.');

gridName = sprintf( ...
    '%dx%d', numPlanes, satsPerPlane);

%% 2. Parse options

p = inputParser;

addParameter(p, 'Mode', 'run');
addParameter(p, 'GSLSeed', 20282001);
addParameter(p, 'ISLSeed', 1);
addParameter(p, 'ModelSeed', 0);
addParameter(p, 'AdaptEpisodes', 5);
addParameter(p, 'RoundTripAdaptation', false);
addParameter(p, 'Background', 'high');
addParameter(p, 'ExistingRunDir', '');
addParameter(p, 'AdaptedModel', '');
addParameter(p, 'ShowPlots', true);

parse(p, varargin{:});

O = p.Results;

O.Mode = lower(string(O.Mode));
O.Background = lower(string(O.Background));

assert(isscalar(O.Mode));

assert(ismember( ...
    O.Mode, ["run", "resume", "show"]), ...
    'Invalid execution mode.');

assert(isscalar(O.Background));

assert(ismember( ...
    O.Background, ...
    ["off", "base", "high", "severe"]), ...
    'Invalid background level.');

validateattributes( ...
    O.GSLSeed, {'numeric'}, ...
    {'scalar', 'integer', 'nonnegative'});

validateattributes( ...
    O.ISLSeed, {'numeric'}, ...
    {'scalar', 'integer', 'nonnegative'});

assert(ismember(O.ModelSeed, [0 1 2]), ...
    'Invalid model seed.');

validateattributes( ...
    O.AdaptEpisodes, {'numeric'}, ...
    {'scalar', 'integer', 'positive'});

validateattributes( ...
    O.RoundTripAdaptation, {'logical'}, ...
    {'scalar'});

validateattributes( ...
    O.ShowPlots, {'logical'}, ...
    {'scalar'});

duration_s = 600;
routeName = 'routeC';

%% 3. Resolve project paths

gslDir = fileparts(mfilename('fullpath'));

repoRoot = fileparts(gslDir);

integrationDir = fullfile( ...
    repoRoot, 'gsl_isl_integration');

adaptScript = fullfile( ...
    integrationDir, 'adapt_isl_model.py');

islScript = fullfile( ...
    integrationDir, 'real_isl.py');

mergeScript = fullfile( ...
    integrationDir, 'merge_e2e_results.py');

oldPath = path;
oldDir = pwd;

cleanupObject = onCleanup( ...
    @() restoreEnvironment(oldPath, oldDir));

addpath(gslDir);

cd(repoRoot);

assert(isfile(fullfile( ...
    gslDir, 'run_final_gsl.m')));

assert(isfile(adaptScript));
assert(isfile(islScript));
assert(isfile(mergeScript));

totalTimer = tic;

fprintf('\n');
fprintf('========================================\n');
fprintf('FINAL GSL-ISL INTEGRATED SIMULATION\n');
fprintf('========================================\n');

fprintf('Grid: %s\n', gridName);
fprintf('Mode: %s\n', char(O.Mode));
fprintf('Duration: %d seconds\n', duration_s);
fprintf('GSL seed: %d\n', O.GSLSeed);
fprintf('ISL seed: %d\n', O.ISLSeed);
fprintf('ISL route: %s\n', routeName);
fprintf('Background: %s\n', char(O.Background));

%% 4. Show existing results

if O.Mode == "show"

    runDir = char(O.ExistingRunDir);

    assert(~isempty(runDir), ...
        'ExistingRunDir is required in show mode.');

    assert(isfolder(runDir), ...
        'Existing result directory not found.');

    finalMatFile = fullfile( ...
        runDir, 'final_integrated_result.mat');

    if isfile(finalMatFile)

        % Load a result produced by the final
        % integrated simulation function.

        S = load(finalMatFile, 'R');

        assert(isfield(S, 'R'));

        R = S.R;

        assert(R.numPlanes == numPlanes);
        assert(R.satsPerPlane == satsPerPlane);
        assert(R.gslSeed == O.GSLSeed);

        assert(strcmp(R.validation, 'PASS'));

        summary = loadVerifiedSummary(runDir);

        assert(isequaln( ...
            R.metrics, summary.metrics), ...
            'Saved MAT / JSON metrics mismatch.');

        R.metrics = summary.metrics;
        R.summary = summary;
        R.outputDir = runDir;

    else

        % Support legacy verified results created
        % before the final integration function.

        GSL = loadExistingGSL( ...
            runDir, ...
            numPlanes, ...
            satsPerPlane, ...
            O.GSLSeed);

        summary = loadVerifiedSummary(runDir);

        assert( ...
            summary.metrics.generated_packets ...
            == GSL.generatedPackets);

        assert( ...
            summary.metrics.gsl_received_packets ...
            == GSL.receivedPackets);

        assert( ...
            summary.metrics.gsl_lost_packets ...
            == GSL.lostPackets);

        R = struct();

        R.grid = gridName;
        R.numPlanes = numPlanes;
        R.satsPerPlane = satsPerPlane;
        R.gslSeed = O.GSLSeed;
        R.outputDir = runDir;
        R.gsl = GSL;
        R.metrics = summary.metrics;
        R.summary = summary;

    end

    R.mode = 'show';
    R.validation = 'SAVED_RESULT_PASS';
    R.elapsedSeconds = toc(totalTimer);

    printFinalResult(R);

    if O.ShowPlots
        plotFinalResult(R);
    end

    return;

end

%% 5. Python environment

fprintf('\n[STEP 1/6] Checking Python...\n');

pythonExe = getenv('GSL_ISL_PYTHON');

if isempty(pythonExe)

    if ispc
        pythonExe = 'python';
    else
        pythonExe = 'python3';
    end

end

runCommand(sprintf( ...
    '"%s" --version', pythonExe));

runCommand(sprintf( ...
    ['"%s" -c "import numpy; ' ...
     'import pandas; import torch"'], ...
    pythonExe));

fprintf('Python environment: PASS\n');

%% 6. Run or reuse GSL

fprintf('\n[STEP 2/6] Preparing final GSL...\n');

gslTimer = tic;

if O.Mode == "resume"

    runDir = char(O.ExistingRunDir);

    assert(~isempty(runDir), ...
        'ExistingRunDir is required in resume mode.');

    GSL = loadExistingGSL( ...
        runDir, numPlanes, satsPerPlane, O.GSLSeed);

    fprintf('Existing GSL result: REUSED\n');

else

    GSL = run_final_gsl( ...
        numPlanes, ...
        satsPerPlane, ...
        O.GSLSeed);

    runDir = char(GSL.outputDir);

end

gslElapsed = toc(gslTimer);

gslFile = fullfile( ...
    runDir, 'gsl_all_packets.csv');

commonFile = fullfile( ...
    runDir, 'common_packets.csv');

assert(isfile(gslFile));
assert(isfile(commonFile));

assert(GSL.generatedPackets == 36000, ...
    'Unexpected GSL generated packet count.');

assert( ...
    GSL.generatedPackets == ...
    GSL.receivedPackets + GSL.lostPackets, ...
    'GSL packet accounting mismatch.');

assert( ...
    GSL.updateCountBefore == GSL.updateCountAfter, ...
    'Frozen GSL model was updated.');

fprintf('Final GSL preparation: PASS\n');

%% 7. Prepare adapted ISL model

fprintf('\n[STEP 3/6] Preparing ISL DDQN model...\n');

adaptTimer = tic;

modelFile = char(O.AdaptedModel);

modelReused = ~isempty(modelFile);

if isempty(modelFile)

    command = sprintf( ...
        ['"%s" -u "%s" ' ...
         '--num-planes %d ' ...
         '--sats-per-plane %d ' ...
         '--model-seed %d ' ...
         '--episodes %d'], ...
        pythonExe, ...
        adaptScript, ...
        numPlanes, ...
        satsPerPlane, ...
        O.ModelSeed, ...
        O.AdaptEpisodes);

    if O.RoundTripAdaptation

        command = sprintf( ...
            '%s --round-trip', command);

    end

    output = runCommand(command);

    tokens = regexp( ...
        output, ...
        '(?m)^ADAPTED_MODEL=([^\r\n]+)', ...
        'tokens');

    assert(isscalar(tokens), ...
        'Cannot resolve adapted model path.');

    modelFile = strtrim(tokens{1}{1});

else

    fprintf('Existing adapted model requested.\n');

end

assert(isfile(modelFile), ...
    'Adapted ISL model not found.');

metadata = validateAdaptedModel( ...
    modelFile, ...
    numPlanes, ...
    satsPerPlane, ...
    O);

adaptElapsed = toc(adaptTimer);

fprintf('ISL model preparation: PASS\n');

fprintf('Model: %s\n', modelFile);

%% 8. Create unique execution directory

stamp = char(datetime( ...
    'now', ...
    'Format', 'yyyyMMdd_HHmmss_SSS'));

executionDir = fullfile( ...
    runDir, ['integrated_' stamp]);

assert(~isfolder(executionDir), ...
    'Execution directory already exists.');

mkdir(executionDir);

islFile = fullfile( ...
    executionDir, 'isl_packets.csv');

%% 9. Run real ISL simulation

fprintf('\n[STEP 4/6] Running real ISL...\n');

fprintf('Duration: %d seconds\n', duration_s);

fprintf('Background: %s\n', char(O.Background));

fprintf('Continuous simulation without resets.\n');

fprintf('This step may take a long time.\n');

command = sprintf( ...
    ['"%s" -u "%s" ' ...
     '--input "%s" ' ...
     '--output "%s" ' ...
     '--num-planes %d ' ...
     '--sats-per-plane %d ' ...
     '--duration-s %d ' ...
     '--route %s ' ...
     '--seed %d ' ...
     '--bg-level %s ' ...
     '--model "%s"'], ...
    pythonExe, ...
    islScript, ...
    commonFile, ...
    islFile, ...
    numPlanes, ...
    satsPerPlane, ...
    duration_s, ...
    routeName, ...
    O.ISLSeed, ...
    char(O.Background), ...
    modelFile);

islTimer = tic;

islOutput = runCommand(command);

islElapsed = toc(islTimer);

assert(isfile(islFile), ...
    'ISL output CSV not found.');

assert(contains( ...
    islOutput, ...
    'Packet ID / injection / delay validation: PASS'), ...
    'ISL validation marker not found.');

fprintf('Real ISL execution: PASS\n');

%% 10. Merge E2E results

fprintf('\n[STEP 5/6] Merging E2E results...\n');

mergeTimer = tic;

command = sprintf( ...
    ['"%s" -u "%s" ' ...
     '--gsl "%s" ' ...
     '--common "%s" ' ...
     '--isl "%s" ' ...
     '--output-dir "%s"'], ...
    pythonExe, ...
    mergeScript, ...
    gslFile, ...
    commonFile, ...
    islFile, ...
    executionDir);

mergeOutput = runCommand(command);

mergeElapsed = toc(mergeTimer);

assert(contains( ...
    mergeOutput, ...
    'FINAL E2E VERIFICATION: PASS'), ...
    'E2E validation marker not found.');

summary = loadVerifiedSummary(executionDir);

M = summary.metrics;

assert( ...
    M.generated_packets == GSL.generatedPackets);

assert( ...
    M.gsl_received_packets == GSL.receivedPackets);

assert( ...
    M.gsl_lost_packets == GSL.lostPackets);

assert( ...
    M.isl_input_packets == GSL.receivedPackets);

assert( ...
    M.generated_packets == ...
    M.e2e_delivered_packets + M.e2e_lost_packets);

assert( ...
    M.e2e_lost_packets == ...
    M.gsl_lost_packets + M.isl_lost_packets);

fprintf('E2E result integration: PASS\n');

%% 11. Build final MATLAB result

fprintf('\n[STEP 6/6] Saving final results...\n');

R = struct();

R.grid = gridName;
R.numPlanes = numPlanes;
R.satsPerPlane = satsPerPlane;
R.mode = char(O.Mode);
R.duration_s = duration_s;
R.route = routeName;
R.background = char(O.Background);
R.gslSeed = O.GSLSeed;
R.islSeed = O.ISLSeed;
R.modelSeed = O.ModelSeed;
R.adaptationEpisodes = O.AdaptEpisodes;
R.roundTripAdaptation = O.RoundTripAdaptation;
R.modelReused = modelReused;
R.modelFile = modelFile;
R.modelMetadata = metadata;
R.gsl = GSL;
R.metrics = M;
R.summary = summary;
R.gslRunDir = runDir;
R.outputDir = executionDir;
R.commonPacketFile = commonFile;
R.islPacketFile = islFile;

R.overallPacketFile = fullfile( ...
    executionDir, 'overall_packets.csv');

R.overallMetricsFile = fullfile( ...
    executionDir, 'overall_metrics.csv');

R.overallLossRunsFile = fullfile( ...
    executionDir, 'overall_loss_runs.csv');

R.gslPreparationTime_s = gslElapsed;
R.adaptationPreparationTime_s = adaptElapsed;
R.islExecutionTime_s = islElapsed;
R.mergeExecutionTime_s = mergeElapsed;
R.elapsedSeconds = toc(totalTimer);
R.additionalE2EDeadline = false;
R.validation = 'PASS';

save(fullfile( ...
    executionDir, ...
    'final_integrated_result.mat'), ...
    'R', '-v7.3');

manifest = struct();

manifest.grid = gridName;
manifest.duration_s = duration_s;
manifest.gsl_seed = O.GSLSeed;
manifest.isl_seed = O.ISLSeed;
manifest.route = routeName;
manifest.background = char(O.Background);
manifest.model_file = modelFile;
manifest.model_seed = O.ModelSeed;
manifest.adaptation_episodes = O.AdaptEpisodes;

manifest.round_trip_adaptation = ...
    O.RoundTripAdaptation;

manifest.model_reused = modelReused;
manifest.gsl_run_dir = runDir;
manifest.output_dir = executionDir;
manifest.validation = 'PASS';

writeJSON( ...
    fullfile(executionDir, ...
    'integration_manifest.json'), ...
    manifest);

printFinalResult(R);

if O.ShowPlots
    plotFinalResult(R);
end

fprintf('\n');
fprintf('FINAL INTEGRATED SIMULATION: PASS\n');

end


%% ====================================================
% Local function: Execute external command
% =====================================================

function output = runCommand(command)

fprintf('\n%s\n\n', command);

[status, output] = system(command, '-echo');

assert(status == 0, ...
    'External command failed:\n%s', output);

end


%% ====================================================
% Local function: Load existing GSL result
% =====================================================

function GSL = loadExistingGSL( ...
    runDir, numPlanes, satsPerPlane, seed)

assert(isfolder(runDir), ...
    'Existing GSL directory not found.');

matFile = fullfile(runDir, 'gsl_result.mat');

assert(isfile(matFile), ...
    'Existing gsl_result.mat not found.');

S = load(matFile, 'R');

assert(isfield(S, 'R'));

GSL = S.R;

assert(GSL.numPlanes == numPlanes, ...
    'Existing GSL plane count mismatch.');

assert(GSL.satsPerPlane == satsPerPlane, ...
    'Existing GSL satellite count mismatch.');

assert(GSL.seed == seed, ...
    'Existing GSL seed mismatch.');

assert(GSL.generatedPackets == 36000);

assert( ...
    GSL.generatedPackets == ...
    GSL.receivedPackets + GSL.lostPackets);

assert( ...
    GSL.updateCountBefore == ...
    GSL.updateCountAfter);

assert(isfile(fullfile( ...
    runDir, 'gsl_all_packets.csv')));

assert(isfile(fullfile( ...
    runDir, 'common_packets.csv')));

GSL.outputDir = runDir;

GSL.commonPacketFile = fullfile( ...
    runDir, 'common_packets.csv');

end


%% ====================================================
% Local function: Validate adapted model metadata
% Java-free implementation
% =====================================================

function metadata = validateAdaptedModel( ...
    modelFile, numPlanes, satsPerPlane, O)

modelDir = fileparts(modelFile);

runRoot = fileparts(modelDir);

metadataFile = fullfile( ...
    runRoot, 'adaptation_metadata.json');

assert(isfile(metadataFile), ...
    'Adaptation metadata not found.');

metadata = jsondecode( ...
    fileread(metadataFile));

assert(strcmp( ...
    metadata.training_grid, '10x10'));

assert(metadata.num_planes == numPlanes);

assert(metadata.sats_per_plane == satsPerPlane);

assert(metadata.model_seed == O.ModelSeed);

assert( ...
    metadata.adaptation_episodes == ...
    O.AdaptEpisodes);

assert( ...
    logical(metadata.round_trip_adaptation) == ...
    O.RoundTripAdaptation);

assert(isempty(metadata.level_ratio), ...
    'Unexpected adaptation level ratio.');

assert(logical(metadata.learning_observed), ...
    'Adaptation learning was not confirmed.');

assert(~logical(metadata.evaluation_round_trip));

assert(~logical(metadata.evaluation_explore));

% Resolve actual and recorded model paths using
% MATLAB built-in fileattrib instead of Java.

[actualOK, actualInfo] = fileattrib(modelFile);

assert(actualOK && isscalar(actualInfo), ...
    'Cannot resolve actual adapted model path.');

[recordedOK, recordedInfo] = fileattrib( ...
    char(metadata.adapted_model));

assert(recordedOK && isscalar(recordedInfo), ...
    'Cannot resolve recorded adapted model path.');

actualFile = actualInfo.Name;

recordedFile = recordedInfo.Name;

if ispc

    assert(strcmpi(actualFile, recordedFile), ...
        'Adapted model metadata path mismatch.');

else

    assert(strcmp(actualFile, recordedFile), ...
        'Adapted model metadata path mismatch.');

end

assert(isfile(fullfile( ...
    modelDir, 'train_log.csv')));

assert(isfile(fullfile( ...
    modelDir, 'eval_log.csv')));

fprintf('Adapted model metadata: PASS\n');

end


%% ====================================================
% Local function: Load verified E2E summary
% =====================================================

function summary = loadVerifiedSummary(runDir)

requiredFiles = {
    'overall_packets.csv'
    'overall_metrics.csv'
    'overall_loss_runs.csv'
    'overall_summary.json'
};

for k = 1:numel(requiredFiles)

    assert(isfile(fullfile( ...
        runDir, requiredFiles{k})), ...
        'Missing result file: %s', ...
        requiredFiles{k});

end

summary = jsondecode(fileread(fullfile( ...
    runDir, 'overall_summary.json')));

assert(strcmp(summary.validation, 'PASS'));

assert( ...
    ~logical(summary.definition.additional_e2e_deadline));

M = summary.metrics;

assert( ...
    M.generated_packets == ...
    M.e2e_delivered_packets + M.e2e_lost_packets);

assert( ...
    M.e2e_lost_packets == ...
    M.gsl_lost_packets + M.isl_lost_packets);

assert( ...
    M.isl_input_packets == M.gsl_received_packets);

assert( ...
    M.e2e_delivered_packets == M.isl_on_time_packets);

T = readtable(fullfile( ...
    runDir, 'overall_packets.csv'));

assert(height(T) == M.generated_packets);

assert(numel(unique(T.packet_id)) == height(T));

assert(sum(T.overall_delivered) == ...
    M.e2e_delivered_packets);

assert(sum(T.overall_lost) == ...
    M.e2e_lost_packets);

end


%% ====================================================
% Local function: Print final results
% =====================================================

function printFinalResult(R)

M = R.metrics;

fprintf('\n');
fprintf('========================================\n');
fprintf('FINAL INTEGRATED RESULT\n');
fprintf('========================================\n');

fprintf('Grid: %s\n', R.grid);

fprintf('Generated packets: %d\n', ...
    M.generated_packets);

fprintf('GSL received: %d\n', ...
    M.gsl_received_packets);

fprintf('GSL lost: %d\n', ...
    M.gsl_lost_packets);

fprintf('GSL PLR: %.6f %%\n', ...
    M.gsl_plr_pct);

fprintf('ISL input: %d\n', ...
    M.isl_input_packets);

fprintf('ISL on-time delivery: %d\n', ...
    M.isl_on_time_packets);

fprintf('ISL physical arrivals: %d\n', ...
    M.isl_physical_arrivals);

fprintf('ISL lost: %d\n', ...
    M.isl_lost_packets);

fprintf('ISL PLR: %.6f %%\n', ...
    M.isl_plr_pct);

fprintf('E2E delivered: %d\n', ...
    M.e2e_delivered_packets);

fprintf('E2E lost: %d\n', ...
    M.e2e_lost_packets);

fprintf('E2E delivery rate: %.6f %%\n', ...
    M.e2e_delivery_rate_pct);

fprintf('E2E PLR: %.6f %%\n', ...
    M.e2e_plr_pct);

fprintf('Mean E2E success delay: %.6f ms\n', ...
    metricNumber(M.mean_e2e_success_delay_ms));

fprintf('Maximum E2E consecutive loss: %d\n', ...
    M.e2e_max_consecutive_loss);

fprintf('GSL handovers: %d\n', ...
    R.gsl.handovers);

fprintf('Additional E2E deadline: NONE\n');

fprintf('Elapsed: %.3f seconds\n', ...
    R.elapsedSeconds);

fprintf('Output: %s\n', R.outputDir);

fprintf('Validation: %s\n', R.validation);

end


%% ====================================================
% Local function: Plot final results
% =====================================================

function plotFinalResult(R)

M = R.metrics;

F = figure( ...
    'Name', ['Final GSL-ISL ' R.grid], ...
    'Color', 'w', ...
    'Position', [100 100 1200 800]);

tiledlayout(2, 2, ...
    'TileSpacing', 'compact', ...
    'Padding', 'compact');

% 1. Packet loss ratio

nexttile;

bar([
    metricNumber(M.gsl_plr_pct)
    metricNumber(M.isl_plr_pct)
    metricNumber(M.e2e_plr_pct)
]);

xticks(1:3);

xticklabels({'GSL', 'ISL', 'E2E'});

ylabel('Packet loss ratio (%)');

title('Packet Loss Ratio');

grid on;

% 2. Packet accounting

nexttile;

bar([
    M.e2e_delivered_packets
    M.gsl_lost_packets
    M.isl_lost_packets
]);

xticks(1:3);

xticklabels({
    'Delivered'
    'GSL loss'
    'ISL loss'
});

ylabel('Packets');

title('End-to-End Packet Accounting');

grid on;

% 3. Delay decomposition

nexttile;

bar([
    metricNumber(M.mean_gsl_success_delay_ms)
    metricNumber(M.mean_isl_success_delay_ms)
    metricNumber(M.mean_e2e_success_delay_ms)
]);

xticks(1:3);

xticklabels({'GSL', 'ISL', 'E2E'});

ylabel('Mean delay (ms)');

title('Delay of E2E Successful Packets');

grid on;

% 4. E2E loss run distribution

nexttile;

L = readtable(fullfile( ...
    R.outputDir, 'overall_loss_runs.csv'));

if isempty(L)

    text(0.5, 0.5, ...
        'No packet loss', ...
        'HorizontalAlignment', 'center');

    xlim([0 1]);

    ylim([0 1]);

else

    histogram(L.length_packets, ...
        'BinMethod', 'integers');

    xlabel('Consecutive lost packets');

    ylabel('Number of loss runs');

    grid on;

end

title('E2E Loss Run Distribution');

sgtitle(sprintf( ...
    'Final GSL-ISL Integration: %s', ...
    R.grid));

savefig(F, fullfile( ...
    R.outputDir, 'final_integrated_result.fig'));

exportgraphics(F, fullfile( ...
    R.outputDir, 'final_integrated_result.png'), ...
    'Resolution', 200);

end


%% ====================================================
% Local function: Convert nullable metric
% =====================================================

function value = metricNumber(value)

if isempty(value)
    value = NaN;
end

end


%% ====================================================
% Local function: Save JSON
% =====================================================

function writeJSON(fileName, data)

fid = fopen(fileName, 'w', 'n', 'UTF-8');

assert(fid >= 0, ...
    'Cannot create JSON file.');

cleanupFile = onCleanup(@() fclose(fid));

fprintf(fid, '%s', ...
    jsonencode(data, 'PrettyPrint', true));

end


%% ====================================================
% Local function: Restore MATLAB environment
% =====================================================

function restoreEnvironment(oldPath, oldDir)

path(oldPath);

cd(oldDir);

end
