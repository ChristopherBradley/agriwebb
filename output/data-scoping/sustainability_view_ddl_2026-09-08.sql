
-- ===== FORAGECASTER_PROD.SUSTAINABILITY.MOB_MORTALITY_STUDY_QUALIFYING_FARMS =====
create or replace view MOB_MORTALITY_STUDY_QUALIFYING_FARMS(
	FARM_ID,
	REGION_ID
) COMMENT='Farms qualifying for the broadscale mortality study (mob). Inclusion criteria: (1) farm exists in GLOBAL_FARMS with a valid REGION_ID and COUNTRY = AU, (2) farm has mob death records in each of 2023, 2024, and 2025, (3) farm has mob paddock load history with stays starting in each of 2023, 2024, and 2025. This view is the single source of truth for mob study population filtering.'
 as
WITH death_years AS (
    SELECT
        FARM_ID,
        COUNT(DISTINCT YEAR(OBSERVATION_DATE)) AS yr_count
    FROM FORAGECASTER_PROD.LIVESTOCK_SOURCE.DEATH_RECORD_MOB
    WHERE IS_DELETED = FALSE
      AND OBSERVATION_DATE IS NOT NULL
      AND OBSERVATION_DATE >= '2023-01-01'
      AND OBSERVATION_DATE <  '2026-01-01'
    GROUP BY FARM_ID
    HAVING COUNT(DISTINCT YEAR(OBSERVATION_DATE)) = 3
),
plh_years AS (
    SELECT
        FARM_ID,
        COUNT(DISTINCT YEAR(START_DATE)) AS yr_count
    FROM FORAGECASTER_PROD.PADDOCK_SOURCE.PADDOCK_LOAD_HISTORIES
    WHERE LIVESTOCK_TYPE = 'mob'
      AND (END_DATE IS NOT NULL OR DAY_COUNT > 0)
      AND START_DATE >= '2023-01-01'
      AND START_DATE <  '2026-01-01'
    GROUP BY FARM_ID
    HAVING COUNT(DISTINCT YEAR(START_DATE)) = 3
)
SELECT gf.FARM_ID, gf.REGION_ID
FROM FORAGECASTER_PROD.FARM_SOURCE.GLOBAL_FARMS gf
INNER JOIN death_years dy ON gf.FARM_ID = dy.FARM_ID
INNER JOIN plh_years py   ON gf.FARM_ID = py.FARM_ID
WHERE gf.COUNTRY = 'AU';

-- ===== FORAGECASTER_PROD.SUSTAINABILITY.IAM_MORTALITY_STUDY_QUALIFYING_FARMS =====
create or replace view IAM_MORTALITY_STUDY_QUALIFYING_FARMS(
	FARM_ID,
	REGION_ID
) COMMENT='Farms qualifying for the broadscale mortality study. Inclusion criteria: (1) farm exists in GLOBAL_FARMS with a valid REGION_ID and COUNTRY = AU, (2) farm has IAM death records in each of 2023, 2024, and 2025, (3) farm has IAM paddock load history with stays starting in each of 2023, 2024, and 2025. This view is the single source of truth for study population filtering.'
 as
WITH death_years AS (
    SELECT
        FARM_ID,
        COUNT(DISTINCT YEAR(OBSERVATION_DATE)) AS yr_count
    FROM FORAGECASTER_PROD.LIVESTOCK_SOURCE.DEATH_RECORD_IAM
    WHERE IS_DELETED = FALSE
      AND OBSERVATION_DATE IS NOT NULL
      AND OBSERVATION_DATE >= '2023-01-01'
      AND OBSERVATION_DATE <  '2026-01-01'
    GROUP BY FARM_ID
    HAVING COUNT(DISTINCT YEAR(OBSERVATION_DATE)) = 3
),
plh_years AS (
    SELECT
        FARM_ID,
        COUNT(DISTINCT YEAR(START_DATE)) AS yr_count
    FROM FORAGECASTER_PROD.PADDOCK_SOURCE.PADDOCK_LOAD_HISTORIES
    WHERE LIVESTOCK_TYPE = 'iam'
      AND (END_DATE IS NOT NULL OR DAY_COUNT > 0)
      AND START_DATE >= '2023-01-01'
      AND START_DATE <  '2026-01-01'
    GROUP BY FARM_ID
    HAVING COUNT(DISTINCT YEAR(START_DATE)) = 3
)
SELECT gf.FARM_ID, gf.REGION_ID
FROM FORAGECASTER_PROD.FARM_SOURCE.GLOBAL_FARMS gf
INNER JOIN death_years dy ON gf.FARM_ID = dy.FARM_ID
INNER JOIN plh_years py   ON gf.FARM_ID = py.FARM_ID
WHERE gf.COUNTRY = 'AU';

-- ===== FORAGECASTER_PROD.SUSTAINABILITY.FLAGGED_FATE_DETAILS =====
create or replace TABLE FLAGGED_FATE_DETAILS (
	FATE_DETAILS VARCHAR(16777216),
	FLAGGED NUMBER(38,0)
)COMMENT='This table contains deduplicated fate details that have been manually assessed as representing a \"real\" mortality event occurring in the month of the record, versus an administrative entry, animal missing for a long time (can''t be confident of month of death) etc.'
;

-- ===== FORAGECASTER_PROD.SUSTAINABILITY.MONTHLY_DEATHS_PER_PADDOCK_ACLAND_DEADPIT_REASSIGN =====
create or replace view MONTHLY_DEATHS_PER_PADDOCK_ACLAND_DEADPIT_REASSIGN(
	FARM_ID,
	PADDOCK_ID,
	CALENDAR_MONTH,
	AGE_CLASS,
	SPECIES,
	SEX,
	BREED,
	DEATH_COUNT
) COMMENT='Monthly livestock death counts attributed to paddock at time of death, by farm, paddock, calendar month, and cohort (age class, species, sex, breed). Paddock is determined by matching death timestamp to paddock stay intervals, with unmatched cases assigned UNKNOWN_PADDOCK_AT_DEATH. Deaths in the dead pit paddock for fewer than REASSIGNMENT_THRESHOLD_DAYS are reassigned to the animal''s previous paddock when one exists, on the basis that the animal likely died (or became mortally ill) in that paddock before being moved. This view serves as the numerator for paddock-level mortality rate calculations.'
 as

-- ============================================================================
-- CONFIGURABLE PARAMETERS
-- Change the value below to adjust the dead pit reassignment threshold.
-- Animals in the dead pit for fewer than this many days are reassigned to
-- their previous paddock (when one exists).
-- ============================================================================
WITH params AS (
    SELECT 7 AS REASSIGNMENT_THRESHOLD_DAYS
),

latest_characteristics AS (
    SELECT
        FARM_ID,
        ID_IAM,
        BIRTH_DATE,
        -- COALESCE nulls to 'Unrecorded' so that cohort grouping columns are never
        -- NULL. This ensures joins to the denominator views (which apply the same
        -- treatment) match correctly — NULL != NULL would silently drop deaths.
        -- Uses 'Unrecorded' rather than 'Unknown' because the source data already
        -- contains the literal string 'Unknown' as a valid breed value.
        COALESCE(BREED, 'Unrecorded')   AS BREED,
        COALESCE(SEX, 'Unrecorded')     AS SEX,
        COALESCE(SPECIES, 'Unrecorded') AS SPECIES
    FROM FORAGECASTER_PROD.LIVESTOCK_SOURCE.CHARACTERISTICS_IAM
    WHERE FARM_ID = TO_BINARY('7CF5A3563F2D9A884C1786EFDF702EABB6F18F96DA17E80A884E885C49052B59', 'HEX')
      AND BIRTH_DATE IS NOT NULL
    QUALIFY ROW_NUMBER() OVER (
        PARTITION BY FARM_ID, ID_IAM
        ORDER BY LAST_MODIFIED_DATE DESC
    ) = 1
),

deaths AS (
    SELECT
        FARM_ID,
        ID_IAM AS LIVESTOCK_ID,
        (OBSERVATION_DATE::DATE)::TIMESTAMP_NTZ AS DEATH_TS,
        DATE_TRUNC('month', (OBSERVATION_DATE::DATE)::TIMESTAMP_NTZ) AS CALENDAR_MONTH
    FROM FORAGECASTER_PROD.LIVESTOCK_SOURCE.DEATH_RECORD_IAM
    WHERE FARM_ID = TO_BINARY('7CF5A3563F2D9A884C1786EFDF702EABB6F18F96DA17E80A884E885C49052B59', 'HEX')
      AND IS_DELETED = FALSE
      AND OBSERVATION_DATE IS NOT NULL
    QUALIFY ROW_NUMBER() OVER (
        PARTITION BY FARM_ID, ID_IAM
        ORDER BY OBSERVATION_DATE DESC,
                 LAST_MODIFIED_DATE DESC,
                 CREATION_DATE DESC
    ) = 1
),

paddock_stays AS (
    SELECT
        plh.FARM_ID,
        plh.PADDOCK_ID,
        plh.LIVESTOCK_ID,
        plh.START_DATE::TIMESTAMP_NTZ AS STAY_START,

        CASE
            WHEN plh.END_DATE IS NULL AND plh.DAY_COUNT > 0
                THEN DATEADD(day, plh.DAY_COUNT, plh.START_DATE::TIMESTAMP_NTZ)
            ELSE plh.END_DATE::TIMESTAMP_NTZ
        END AS STAY_END

    FROM FORAGECASTER_PROD.PADDOCK_SOURCE.PADDOCK_LOAD_HISTORIES plh
    WHERE plh.LIVESTOCK_TYPE = 'iam'
      AND plh.FARM_ID = TO_BINARY('7CF5A3563F2D9A884C1786EFDF702EABB6F18F96DA17E80A884E885C49052B59', 'HEX')
      AND (plh.END_DATE IS NOT NULL OR plh.DAY_COUNT > 0)
),

-- Match each death to its paddock at time of death, keeping the stay start
-- so we can compute duration in the death paddock for reassignment logic.
death_paddock_match AS (
    SELECT
        d.FARM_ID,
        d.LIVESTOCK_ID,
        d.DEATH_TS,
        d.CALENDAR_MONTH,
        ps.PADDOCK_ID,
        ps.STAY_START AS DEATH_PADDOCK_STAY_START
    FROM deaths d
    LEFT JOIN paddock_stays ps
        ON ps.FARM_ID = d.FARM_ID
       AND ps.LIVESTOCK_ID = d.LIVESTOCK_ID
       AND d.DEATH_TS >= ps.STAY_START
       -- Use <= rather than < because stays are commonly closed on the date of
       -- death, making STAY_END equal to the start-of-day DEATH_TS. Strict <
       -- would fail to match these, leaving ~95% of deaths unattributed.
       AND d.DEATH_TS <= ps.STAY_END
    QUALIFY ROW_NUMBER() OVER (
        PARTITION BY d.FARM_ID, d.LIVESTOCK_ID, d.DEATH_TS
        ORDER BY ps.STAY_START DESC, ps.PADDOCK_ID DESC
    ) = 1
),

-- Find the paddock stay immediately before the death paddock for each animal.
previous_paddock AS (
    SELECT
        dpm.FARM_ID,
        dpm.LIVESTOCK_ID,
        dpm.DEATH_TS,
        ps.PADDOCK_ID AS PREVIOUS_PADDOCK_ID
    FROM death_paddock_match dpm
    INNER JOIN paddock_stays ps
        ON ps.FARM_ID      = dpm.FARM_ID
       AND ps.LIVESTOCK_ID = dpm.LIVESTOCK_ID
       AND ps.STAY_START   < dpm.DEATH_PADDOCK_STAY_START
    QUALIFY ROW_NUMBER() OVER (
        PARTITION BY dpm.FARM_ID, dpm.LIVESTOCK_ID, dpm.DEATH_TS
        ORDER BY ps.STAY_START DESC, ps.PADDOCK_ID DESC
    ) = 1
),

deaths_enriched AS (
    SELECT
        dpm.FARM_ID,
        dpm.LIVESTOCK_ID,
        dpm.DEATH_TS,
        dpm.CALENDAR_MONTH,

        -- Dead pit reassignment: if the animal was in the dead pit for fewer
        -- than REASSIGNMENT_THRESHOLD_DAYS and has a previous paddock, attribute
        -- the death to that previous paddock instead. The animal likely died (or
        -- became mortally ill) there before being moved to the dead pit.
        CASE
            WHEN dpm.PADDOCK_ID = TO_BINARY('9644B3724C24982FBF62227C24121B518B0F52EC62A5544B8BF7757E1F63EB54', 'HEX')
                 AND DATEDIFF(day, dpm.DEATH_PADDOCK_STAY_START, dpm.DEATH_TS) < p.REASSIGNMENT_THRESHOLD_DAYS
                 AND pp.PREVIOUS_PADDOCK_ID IS NOT NULL
            THEN pp.PREVIOUS_PADDOCK_ID
            ELSE COALESCE(dpm.PADDOCK_ID, TO_BINARY('UNKNOWN_PADDOCK_AT_DEATH', 'UTF8'))
        END AS PADDOCK_ID,

        lc.BIRTH_DATE,
        lc.BREED,
        lc.SEX,
        lc.SPECIES,

        CASE
            WHEN dpm.DEATH_TS < DATEADD(month,  6, lc.BIRTH_DATE) THEN '0-6 months'
            WHEN dpm.DEATH_TS < DATEADD(month, 12, lc.BIRTH_DATE) THEN '6-12 months'
            WHEN dpm.DEATH_TS < DATEADD(month, 24, lc.BIRTH_DATE) THEN '12-24 months'
            ELSE '>24 months'
        END AS AGE_CLASS

    FROM death_paddock_match dpm
    CROSS JOIN params p
    INNER JOIN latest_characteristics lc
        ON lc.FARM_ID = dpm.FARM_ID
       AND lc.ID_IAM  = dpm.LIVESTOCK_ID
    LEFT JOIN previous_paddock pp
        ON pp.FARM_ID      = dpm.FARM_ID
       AND pp.LIVESTOCK_ID = dpm.LIVESTOCK_ID
       AND pp.DEATH_TS     = dpm.DEATH_TS
)

SELECT
    FARM_ID,
    PADDOCK_ID,
    CALENDAR_MONTH,
    AGE_CLASS,
    SPECIES,
    SEX,
    BREED,
    COUNT(*) AS DEATH_COUNT
FROM deaths_enriched
GROUP BY
    FARM_ID, PADDOCK_ID, CALENDAR_MONTH, AGE_CLASS, SPECIES, SEX, BREED
ORDER BY
    FARM_ID, PADDOCK_ID, CALENDAR_MONTH, AGE_CLASS, SPECIES, SEX, BREED;

-- ===== FORAGECASTER_PROD.SUSTAINABILITY.IAM_MORTALITY_STUDY_CATTLE_GRAZABLE_PADDOCKS =====
create or replace view IAM_MORTALITY_STUDY_CATTLE_GRAZABLE_PADDOCKS(
	FARM_ID,
	PADDOCK_ID,
	LANDSIZE_HA,
	PASTURE_STATE_RAW,
	PASTURE_STATE_GROUP
) COMMENT='Per-paddock list defining the IAM operation envelope for the IAM mortality study (2023-2025). A paddock is in scope if any IAM cattle grazed it (head_count > 0) at any point in the study window. Paddocks grazed only by MOB livestock, only by sheep, or only by unrecorded-species livestock are out of scope: they do not represent area the IAM cattle operation has used.  Area: this view exposes landsize_ha (the full paddock area). The arable subset (arablelandsize_ha) is not used because total area is what animals physically occupy, and arable area can substantially under- represent grazable land where pasture covers timbered or unimproved country. Switching to landsize_ha is consistent throughout this study.  Zero-area paddocks: paddocks where landsize_ha is null or 0 are retained in this view (they are part of the IAM cattle operation history) but flagged via the area being null/zero. Downstream views must restrict to landsize_ha > 0 wherever density (head/area) or MJ-density is computed, since these quantities are undefined without area. Exposure counts that do not involve area (e.g. cohort animal-days) can include zero-area paddocks.  pasture_state_group classifies the paddock into one of five groups for downstream density/exposure decomposition: - yard (raw pasture_state = \"Yard\") - pen (raw pasture_state = \"Pen\")- feedlot (raw pasture_state = \"Feedlot\") - laneway (raw pasture_state = \"Laneway\") - grazing   (everything else: Grazing, Cropping, Vegetation, Hay, RestorationZone, Wetland, etc., plus null pasture_state) Confinement states (yard, pen, feedlot, laneway) and grazing are treated separately downstream because they represent qualitatively different management situations even when their nominal head/ha values are similar. Unknown/future pasture_state values are folded into the grazing group by default; this is the safer direction (a new state is treated as grazing unless explicitly reclassified later).  Note on PLH MJ field semantics (for downstream views aggregating energy demand): load_mj_per_day in PADDOCK_LOAD_HISTORIES is recorded per animal, not per mob. For correct total daily MJ demand of a stay, multiply by head_count. This is a no-op for IAM rows (head_count = 1) but materially changes MOB aggregations.  Scope: farms listed in IAM_MORTALITY_STUDY_QUALIFYING_FARMS_dev. Source views: PADDOCK_LOAD_HISTORIES, CHARACTERISTICS_IAM, GLOBAL_PADDOCKS.'
 as

WITH qualifying_farms AS (
    SELECT DISTINCT farm_id
    FROM FORAGECASTER_PROD.SUSTAINABILITY.IAM_MORTALITY_STUDY_QUALIFYING_FARMS_dev
),

iam_cattle_paddocks AS (
    SELECT DISTINCT plh.farm_id, plh.paddock_id
    FROM FORAGECASTER_PROD.PADDOCK_SOURCE.PADDOCK_LOAD_HISTORIES AS plh
    INNER JOIN qualifying_farms AS qf
        ON plh.farm_id = qf.farm_id
    INNER JOIN FORAGECASTER_PROD.LIVESTOCK_SOURCE.CHARACTERISTICS_IAM AS ci
        ON plh.livestock_id = ci.id_iam
       AND plh.farm_id      = ci.farm_id
    WHERE plh.livestock_type = 'iam'
      AND LOWER(ci.species)  = 'cattle'
      AND plh.head_count > 0
      AND plh.start_date::DATE <= '2025-12-31'
      AND COALESCE(plh.end_date::DATE,
                   DATEADD('day', plh.day_count, plh.start_date::DATE)) >= '2023-01-01'
)

SELECT
    icp.farm_id,
    icp.paddock_id,
    gp.landsize_ha,
    gp.pasture_state                                          AS pasture_state_raw,
    CASE LOWER(COALESCE(gp.pasture_state, ''))
        WHEN 'yard'    THEN 'yard'
        WHEN 'pen'     THEN 'pen'
        WHEN 'feedlot' THEN 'feedlot'
        WHEN 'laneway' THEN 'laneway'
        ELSE 'grazing'
    END                                                       AS pasture_state_group
FROM iam_cattle_paddocks AS icp
INNER JOIN FORAGECASTER_PROD.PADDOCK_SOURCE.GLOBAL_PADDOCKS AS gp
    ON icp.farm_id    = gp.farm_id
   AND icp.paddock_id = gp.paddock_id;
