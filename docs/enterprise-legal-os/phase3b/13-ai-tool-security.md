# AI tool security

The existing graph exposes only the five read-only legal search families. Inputs are bounded text, tool family is checked and actor capability/scope is revalidated before retrieval. The scoped client rejects unknown RPCs and uses RLS-filtered SQL before data enters legacy or hybrid ranking. Model-suggested operations carry no write authority. Draft and correction operations remain authorization-bound HTTP flows. Evidence collection and deterministic citation checks are preserved.

The current knowledge access model uses a reviewed synthetic corpus in tests. No corporate connector or new agent was added. Source ACL refresh, legal evidentiary corpus qualification and model-provider rights/retention are release gates. [Tool policy](../../../enterprise/tools.py) · [Scoped data](../../../enterprise/scoped_data.py) · [Legal agent](../../../legal_agent.py)
