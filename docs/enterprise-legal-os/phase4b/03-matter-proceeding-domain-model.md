# Matter and proceeding domain

A one-to-one litigation profile extends the shared matter. Each proceeding owns its identifier, forum, level, year, circuit, position, state, and parent. Child proceedings retain lineage independently of the parent's outcome. Entries and audit history use composite foreign keys. Case numbers are unique by matter, level, forum and reported year. [Schema](../../../migrations/phase4b_litigation.sql)
