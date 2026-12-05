function P=evaluateGSLPackets(L,CFG,t,packetIDs,draw)
% Evaluate scheduled packets using global timestamps, IDs and paired draws.
ix=discretize(t,L.time_s);
assert(all(isfinite(ix)),'GSL:PacketTime');
n=numel(t);
id=L.servingSatID(ix); outage=id==0;
snr=L.snr_dB(ix); elev=L.elevation_deg(ix);
channelLoss=zeros(n,1); testFade=zeros(n,1);
if ismember('baseSNR_dB',L.Properties.VariableNames)
    C=gslChannel(CFG);
    channelLoss=interp1(C.time_s,C.correlatedLoss_dB,t);
    testFade=interp1(C.time_s,C.testFadeLoss_dB,t);
    snr=L.baseSNR_dB(ix)-channelLoss-testFade;
end
interrupted=false(n,1); event=false(n,1);
for ht=L.time_s(logical(L.handoverEvent)).'
    % Tolerance only removes machine-roundoff at the half-open interval endpoints.
    tol=16*eps(max(1,abs(ht+CFG.handoverInterruption_s)));
    interrupted=interrupted | (t>=ht-tol & t<ht+CFG.handoverInterruption_s-tol);
    first=find(t>=ht-tol,1); if ~isempty(first), event(first)=true; end
end
hoLoss=~outage & interrupted;
attempted=~outage & ~hoLoss; % reaches PHY only after outage/HO priorities
per=nan(n,1); ebNo=per; cw=per; phyStatus=repmat("NOT_EVALUATED",n,1);
if any(attempted)
    [per(attempted),ebNo(attempted),cw(attempted),phyStatus(attempted)] = getPERfromSNR(snr(attempted),CFG);
end
known=attempted & isfinite(per); pending=attempted & ~known;
rx=zeros(n,1); phyLoss=zeros(n,1); rx(pending)=NaN; phyLoss(pending)=NaN;
phyLoss(known)=double(draw(known)<per(known));
rx(known)=1-phyLoss(known);
lost=double(outage)+double(hoLoss)+phyLoss;
cause=repmat("UNRESOLVED_PHY",n,1);
cause(outage)="OUTAGE_LOSS"; cause(hoLoss)="HANDOVER_LOSS";
cause(known & phyLoss==1)="PHY_LOSS"; cause(known & rx==1)="SUCCESS";
P=table(packetIDs,t,id,true(n,1),rx,lost,cause,elev,snr,ebNo,cw,per,interrupted, ...
    'VariableNames',{'packetID','time_s','servingSatID','generated','received','lost', ...
    'lossCause','servingElevation_deg','snr_dB','ebNo_dB','codewordErrorRate','phyPER','handoverInterruption'});
P.phyStatus=phyStatus; P.phy_loss=phyLoss; P.handover_loss=hoLoss; P.outage_loss=outage;
if isfield(CFG,'phyModel') && strcmp(CFG.phyModel,'TOOLBOX_AR4JA_AWGN')
    P.phyPER_lower95=nan(n,1); P.phyPER_upper95=nan(n,1);
    [~,~,~,~,lo,hi]=getGSLToolboxPER(snr(attempted),CFG);
    P.phyPER_lower95(attempted)=lo; P.phyPER_upper95(attempted)=hi;
end
P.outcome_pending=pending; P.attempted=attempted; P.transmitted=attempted;
P.not_transmitted=~attempted; P.link_loss=phyLoss; % compatibility: PHY only
P.packet_id=P.packetID; P.serving_sat_id=P.servingSatID; P.per=P.phyPER;
P.propagation_delay_ms=L.propagationDelay_ms(ix);
serializedInformationBits=gslPacketInformationBits(CFG);
if isfield(CFG,'phyModel') && strcmp(CFG.phyModel,'TOOLBOX_AR4JA_AWGN')
    P.phyPaddedInformationBits=repmat(serializedInformationBits,n,1);
    P.phyTransmittedCodedBits=repmat(2*serializedInformationBits,n,1);
end
P.transmission_delay_ms=repmat(1000*serializedInformationBits/CFG.linkDataRate_bps,n,1);
P.packet_interval_s=repmat(1/CFG.packetRate_pps,n,1);
P.handover_event=event; P.handover_state=P.handoverInterruption;
% GSL ends at the receiving satellite; no ISL hops/deadline are included.
delay_s=P.propagation_delay_ms/1000+P.transmission_delay_ms/1000+CFG.receiverProcessing_s;
P.generationTime_s=t;
P.arrivalTime_s=nan(n,1); P.arrivalTime_s(rx==1)=t(rx==1)+delay_s(rx==1);
P.deadlineTime_s=t+CFG.gslDeadline_s;
P.latency_ms=nan(n,1); P.latency_ms(rx==1)=1000*delay_s(rx==1);
P.onTime=rx==1 & P.arrivalTime_s<=P.deadlineTime_s;
P.late=rx==1 & ~P.onTime;
P.finalStatus=repmat("UNRESOLVED",n,1);
P.finalStatus(lost==1)="LOST"; P.finalStatus(P.onTime)="ON_TIME"; P.finalStatus(P.late)="LATE";
P.finalTime_s=t;
P.finalTime_s(known)=t(known)+delay_s(known);
P.finalTime_s(pending)=Inf;
P.lossTime_s=nan(n,1); P.lossTime_s(lost==1)=P.finalTime_s(lost==1);
P.lossLocation=repmat("NONE",n,1);
P.lossLocation(outage)="GROUND_STATION: no visible satellite";
P.lossLocation(hoLoss)="GROUND_STATION: handover, not transmitted";
P.lossLocation(known & phyLoss==1)="UPLINK: "+string(CFG.gsName)+" -> satellite "+string(id(known & phyLoss==1));
P.source=repmat(string(CFG.gsName),n,1);
P.destinationSatelliteID=id;
if isfield(CFG,'constellationType') && ismember(string(CFG.constellationType),["iridium","moving_grid"])
    P.destinationPlaneIndex=nan(n,1);
    P.destinationSatelliteInPlane=nan(n,1);
    selected=id>0;
    [planes,within]=gslSatelliteGrid(CFG);
    P.destinationPlaneIndex(selected)=planes(id(selected));
    P.destinationSatelliteInPlane(selected)=within(id(selected));
end
P.channelPerturbation_dB=channelLoss; P.syntheticFade_dB=testFade;
P.txPower_dBW=repmat(CFG.groundTxPower_dBW,n,1);
P.copyID=ones(n,1); % original IDs are unique; replication is not implemented
P.phyRandomDraw=draw;
if ismember('atmosphericLoss_dB',L.Properties.VariableNames)
    for field={'gasLoss_dB','cloudLoss_dB','rainLoss_dB','atmosphericLoss_dB','weatherName'}
        P.(field{1})=L.(field{1})(ix);
    end
end
% Every packet has exactly one cause. Unknown PHY is never relabeled SUCCESS.
end
