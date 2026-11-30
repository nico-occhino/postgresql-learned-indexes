CREATE EXTENSION vector;
CREATE EXTENSION lmi VERSION '0.3';
CREATE TABLE golden_input(id int PRIMARY KEY, v vector(768));
\copy golden_input FROM 'golden-input.csv' CSV
\copy lmi_research.models FROM 'clip-model.csv' CSV
\copy (SELECT id, array_to_json(lmi_research.router_logits(payload,v)) AS logits FROM golden_input CROSS JOIN lmi_research.models ORDER BY id) TO 'observed-logits.csv' CSV HEADER
