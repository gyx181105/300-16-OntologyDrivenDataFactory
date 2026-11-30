from datetime import datetime,timezone
from odge.evolution.models import Feedback
from odge.evolution.learning_factory import build_training
from odge.ontology.concepts import OntologySnapshot

def test_training_conflict_and_dedup():
    snapshot=OntologySnapshot.model_validate({"ontology_id":"m","version":"1","concepts":[{"concept_id":"a","label":"A","semantic_type":"identifier"},{"concept_id":"b","label":"B","semantic_type":"identifier"}]})
    def record(i,concept):
        return Feedback(feedback_id=str(i),project_id="p",source_id="s",table_id=str(i),snapshot_id=str(i),field_id="f0",field_name=" PAT ",physical_type="string",ontology_id="m",ontology_version="1",reviewer_id="r",reviewed_at=datetime.now(timezone.utc),decision="correct",concept_id=concept)
    result=build_training([record(1,"a"),record(2,"a")],"p",snapshot)
    assert result["sample_count"]==1
    assert result["samples"][0]["negative_status"]=="unverified"
    assert build_training([record(1,"a"),record(2,"b")],"p",snapshot)["sample_count"]==0
