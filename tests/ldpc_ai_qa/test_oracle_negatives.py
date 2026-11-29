import copy
import numpy as np
from nr_ai_qa.ldpc.qualification import qualify
from nr_ai_qa.qa.oracle import geometry, matched_indices, matched_reference, segmented_reference
from nr_ai_qa.qa.runner import load_profiles, validate_case
from nr_ai_qa.qa.coverage_registry import IMAGE_DIGEST
from nr_ai_qa.qa.runner import PINNED_COMMIT


def test_mutated_index_and_rv_change_rate_matched_bits():
    geo = geometry(288, 379/1024)
    encoded = np.random.default_rng(7).integers(0, 2, size=(geo.n, geo.count), dtype=np.uint8)
    indices = matched_indices(geo, 768, 2, 1)
    expected = matched_reference(encoded, indices)
    mutated = list(indices)
    mutated[0] = mutated[0].copy()
    position = next(i for i in range(len(expected)) if encoded[(mutated[0][i] + 1) % geo.n, 0] != expected[i])
    mutated[0][position] = (mutated[0][position] + 1) % geo.n
    assert not np.array_equal(expected, matched_reference(encoded, tuple(mutated)))
    assert not np.array_equal(expected, matched_reference(encoded, matched_indices(geo, 768, 2, 0)))


def test_reordered_code_blocks_change_reference():
    case = validate_case(load_profiles()['SEG-BG2-TWO'])
    geo = geometry(case.tb_size, case.code_rate)
    payload = np.random.default_rng(4).integers(0, 256, size=case.tb_size//8, dtype=np.uint8)
    blocks = segmented_reference(payload, geo)
    assert geo.count == 2 and not np.array_equal(blocks, blocks[:, ::-1])


def test_fake_detection_and_missing_clean_cannot_qualify():
    case = validate_case(load_profiles()['FAULT-RM-FLIP']).model_dump(mode='json')
    env = {'commit': PINNED_COMMIT, 'compute_capability':'9.0', 'image_digest':IMAGE_DIGEST}
    result = {'case_id':case['case_id'],'test_parameters':case,'status':'EXPECTED_DETECTION',
              'SDK_commit':PINNED_COMMIT,'GPU':'NVIDIA H20','CUDA_version':'13.3',
              'actual_result':{'gpu_execution_started':True,'environment':env,'payload_sha256':'1'*64,
                  'encoded_sha256':'2'*64,'checks':{},'fault':{'location':'after_rate_matching',
                  'seed':case['seed'],'first_difference':{'count':1}}}}
    target = [{'obligation_id':'FAULT', 'required_checks':['paired_fault_detection']}]
    assert qualify(case, result, target)['qualified_obligations'] == []
    fake = copy.deepcopy(result)
    fake['actual_result']['clean_control_checks'] = {'payload_recovered': True}
    fake['actual_result']['fault']['first_difference']['count'] = 0
    assert qualify(case, fake, target)['qualified_obligations'] == []
