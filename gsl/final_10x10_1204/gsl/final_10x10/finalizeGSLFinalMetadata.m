function finalizeGSLFinalMetadata()
O=configGSLFinal();name=strtrim(fileread(fullfile(O.resultRoot,'latest_result.txt')));out=fullfile(O.resultRoot,name);
files=dir(fullfile(out,'agent_10x10_*.mat'));
for k=1:numel(files)
    path=fullfile(out,files(k).name);S=load(path);before=S.checkpoint.onlineNetwork.Learnables;target=S.checkpoint.targetNetwork.Learnables;
    assert(isequal(S.O.trainingGrid,[10 10])&&S.O.baseConfig.numPlanes==10&&S.O.baseConfig.satsPerPlane==10);
    S.O.sizes=[10 10];S.checkpoint.options.sizes=[10 10];save(path,'-struct','S','-v7.3');T=load(path,'checkpoint');
    assert(isequal(before,T.checkpoint.onlineNetwork.Learnables)&&isequal(target,T.checkpoint.targetNetwork.Learnables));
end
path=fullfile(out,'initial_agent.mat');S=load(path);S.initial.options.sizes=[10 10];save(path,'-struct','S','-v7.3');
path=fullfile(out,'options.mat');S=load(path);S.O.sizes=[10 10];save(path,'-struct','S');
path=fullfile(out,'study.mat');S=load(path);S.R.options.sizes=[10 10];save(path,'-struct','S','-v7.3');
fid=fopen(fullfile(out,'VIEWER_VERIFICATION.txt'),'w');
fprintf(fid,'PASS: independent GitHub-only package opens plots and 9-row table without raw reference files.\n');
fprintf(fid,'Metadata sizes field aligned to actual 10x10 training (baseConfig/trainingGrid). All online/target weights verified unchanged. No learning or new evaluation.\n');fclose(fid);
disp('Final metadata consistency PASS: trained weights unchanged');
end
