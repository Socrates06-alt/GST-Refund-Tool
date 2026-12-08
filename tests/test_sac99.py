import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import gstrefund as v

def test_sac99_is_input_services():
    assert v.category_of('RAW METERILAS', 'JOB WORK', {}, '9988')[0] == 'Input Services'
    assert v.category_of('Fixed Asset', 'x', {'group_category': {'Fixed Asset': 'Capital Goods'}}, '998898')[0] == 'Input Services'

def test_goods_hsn_unchanged():
    assert v.category_of('RAW METERILAS', 'UPPER', {}, '640610')[0] == 'Inputs'
    assert v.category_of('Fixed Asset', 'GLUE GUN', {}, '8467')[0] == 'Capital Goods'
    assert v.category_of('Primary', 'CUTTER', {}, '')[0] == 'Inputs'

if __name__ == '__main__':
    test_sac99_is_input_services(); test_goods_hsn_unchanged(); print('ok')
