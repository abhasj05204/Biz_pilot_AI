import pytest
from validate_startup import evaluate
class Model:
    classes_=['food','tech']
    def predict(self,texts):
        return ['food' if 'meal' in t else 'tech' for t in texts]
def test_external_cases():
    cases=[{'description':'meal delivery','industry':'food'},{'description':'software tool','industry':'tech'}]
    assert evaluate(Model(),cases,[])['macro_f1']==1
    with pytest.raises(ValueError):
        evaluate(Model(),cases,[{'description':' MEAL delivery '}])
    with pytest.raises(ValueError):
        evaluate(Model(),cases[:1],[])
