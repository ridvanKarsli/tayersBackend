package tr.tayers.domain.repository;

import tr.tayers.domain.model.SchemaVersion;

public interface SchemaVersionRepository {

    /** En son başarılı migration'ın sürümü. */
    SchemaVersion findCurrent();
}
