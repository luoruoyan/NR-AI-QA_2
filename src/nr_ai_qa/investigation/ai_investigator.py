"""Bounded model suggestions reference approved experiments and evidence only."""
import hashlib
import json
from typing import Literal
from pydantic import Field
from nr_ai_qa.ai.schemas import StrictModel
from nr_ai_qa.ai.llm_client import LlmError
from nr_ai_qa.investigation.experiments import validate_experiment


class Proposal(StrictModel):
    anomaly_id: str
    hypothesis_ids: list[str] = Field(max_length=4)
    evidence_ids: list[str] = Field(max_length=4)
    experiment_id: str
    action_type: Literal['REPLAY_EXACT','PARAMETER_BOUNDARY_SWEEP','INDEPENDENT_SDK_PROBE',
        'CROSS_PIPELINE_COMPARISON','PAIRED_CONTROL','NUMERICAL_REFERENCE','STATISTICAL_CONFIRMATION','HOST_CALL_PATH_AUDIT']
    expected_discriminator: str = Field(max_length=400)
    required_oracle_ids: list[str] = Field(max_length=4)


class InvestigationResponse(StrictModel):
    recommendations: list[Proposal] = Field(max_length=3)
    explanation: str = Field(max_length=500)


def validate_response(raw, context, experiments):
    response=InvestigationResponse.model_validate(raw)
    accepted=[];rejected=[];seen=set()
    for p in response.recommendations:
        x=p.model_dump();eid=p.experiment_id
        reason=None
        if eid in seen: reason='DUPLICATE'
        seen.add(eid)
        if eid not in context['allowed_experiment_ids'] or eid not in experiments: reason='UNKNOWN_EXPERIMENT'
        else:
            e=validate_experiment(experiments[eid],remaining_gpu=context['budget']['gpu_seconds'],remaining_tb=context['budget']['tb'])
            if p.anomaly_id != e['anomaly_id'] or p.action_type != e['action']: reason='ACTION_OR_ANOMALY_MISMATCH'
            elif not p.hypothesis_ids or not set(p.hypothesis_ids)<=set(e['hypothesis_ids']): reason='UNKNOWN_HYPOTHESIS'
            elif not p.evidence_ids or not set(p.evidence_ids)<=set(context['allowed_evidence_ids']): reason='UNKNOWN_EVIDENCE'
            elif set(p.required_oracle_ids)!=set(e['required_oracle_ids']): reason='ORACLE_MISMATCH'
            elif len(p.expected_discriminator.strip())<12: reason='NO_DISCRIMINATOR'
            elif eid=='NOISE-NUMERIC' and not ('llr' in p.expected_discriminator.lower() and
                     any(x in p.expected_discriminator.lower() for x in ('clean','repeat','baseline'))):
                reason='NO_OBSERVABLE_DISCRIMINATOR'
        if reason: rejected.append({'experiment_id':eid,'reason':reason})
        else: accepted.append(x)
    return accepted,rejected


def ask(client,context,experiments,*,followup_store=None,investigation_id=None,proposal_id=None):
    if followup_store is not None and (not investigation_id or not proposal_id):
        raise ValueError('Follow-up requires investigation and proposal identity')
    response=None
    try:
        response=client.request('triage','pusch',context,InvestigationResponse)
        accepted,rejected=validate_response(response,context,experiments)
        client.validated(bool(accepted),response if accepted else None)
        result={'mode':client.mode,'response':response,'accepted':accepted,'rejected':rejected,
                'response_sha256':hashlib.sha256(json.dumps(response,sort_keys=True,ensure_ascii=False).encode()).hexdigest(),
                'calls':client.calls}
    except (LlmError,ValueError,TypeError) as exc:
        if client.calls: client.validated(False)
        result={'mode':client.mode,'response':response,'accepted':[],
                'response_sha256':hashlib.sha256(json.dumps(response,sort_keys=True,ensure_ascii=False).encode()).hexdigest() if response is not None else None,
                'rejected':[{'reason':type(exc).__name__,'detail':str(exc)[:200]}],'calls':client.calls}
    if followup_store is not None:
        for index,item in enumerate(result['rejected']):
            reason=item.get('reason','UNKNOWN')
            state=('PROPOSAL_REJECTED_EVIDENCE' if reason=='UNKNOWN_EVIDENCE' else
                   'PROPOSAL_REJECTED_DISCRIMINATION' if reason in {'NO_DISCRIMINATOR','NO_OBSERVABLE_DISCRIMINATOR'} else
                   'PROPOSAL_REJECTED_FORMAT')
            followup_store.record(f'{investigation_id}:{proposal_id}:rejected-{index}','PUSCH',proposal_id,1,state,
                reason=reason,next_action='Review rejection and redesign or repair with existing evidence; revalidate before execution')
        for index,item in enumerate(result['accepted']):
            followup_store.record(f'{investigation_id}:{proposal_id}:accepted-{index}','PUSCH',proposal_id,1,'PROPOSAL_ACCEPTED',
                next_action='Check catalog availability, budget and frozen plan before execution')
    return result
