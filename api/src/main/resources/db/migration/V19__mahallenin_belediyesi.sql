-- Aynı ilçede aynı adı taşıyan mahalleler bağlı oldukları belediyeden ayırt edilir. Köylerde boştur.
ALTER TABLE source_tuik_settlements ADD COLUMN municipality TEXT;
COMMENT ON COLUMN source_tuik_settlements.municipality IS 'Mahallenin bağlı olduğu belediye; köylerde NULL';
