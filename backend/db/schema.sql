IF NOT EXISTS (
    SELECT 1
    FROM sys.tables
    WHERE name = 'NexusUsers'
)
BEGIN
    CREATE TABLE dbo.NexusUsers (
        uniqueID UNIQUEIDENTIFIER NOT NULL PRIMARY KEY,
        username NVARCHAR(100) NOT NULL UNIQUE,
        passwordHash NVARCHAR(255) NOT NULL,
        createdAt DATETIME2 NOT NULL,
        isAdmin BIT NOT NULL CONSTRAINT DF_NexusUsers_isAdmin DEFAULT (0),
        adminTotpSecretEncrypted NVARCHAR(512) NULL,
        adminTotpEnabled BIT NOT NULL CONSTRAINT DF_NexusUsers_adminTotpEnabled DEFAULT (0),
        adminTotpLastCounter BIGINT NULL
    )
END

-- Additive migration for existing accounts. Existing users remain regular users.
IF COL_LENGTH('dbo.NexusUsers', 'isAdmin') IS NULL
BEGIN
    ALTER TABLE dbo.NexusUsers
        ADD isAdmin BIT NOT NULL CONSTRAINT DF_NexusUsers_isAdmin DEFAULT (0)
END

IF COL_LENGTH('dbo.NexusUsers', 'adminTotpSecretEncrypted') IS NULL
BEGIN
    ALTER TABLE dbo.NexusUsers
        ADD adminTotpSecretEncrypted NVARCHAR(512) NULL
END

IF COL_LENGTH('dbo.NexusUsers', 'adminTotpEnabled') IS NULL
BEGIN
    ALTER TABLE dbo.NexusUsers
        ADD adminTotpEnabled BIT NOT NULL CONSTRAINT DF_NexusUsers_adminTotpEnabled DEFAULT (0)
END

IF COL_LENGTH('dbo.NexusUsers', 'adminTotpLastCounter') IS NULL
BEGIN
    ALTER TABLE dbo.NexusUsers
        ADD adminTotpLastCounter BIGINT NULL
END

IF NOT EXISTS (
    SELECT 1
    FROM sys.tables
    WHERE name = 'NexusDataSources'
)
BEGIN
    CREATE TABLE dbo.NexusDataSources (
        UniqueID UNIQUEIDENTIFIER NOT NULL PRIMARY KEY,
        ownerUniqueID UNIQUEIDENTIFIER NOT NULL,
        displayName NVARCHAR(150) NOT NULL,
        provider NVARCHAR(100) NOT NULL,
        endpoint NVARCHAR(500) NOT NULL,
        logoUrl NVARCHAR(500) NULL,
        settingsJson NVARCHAR(MAX) NULL,
        secretsEncrypted NVARCHAR(MAX) NULL,
        CATO_API_URL NVARCHAR(500) NULL,
        CATO_API_KEY NVARCHAR(500) NULL,
        CATO_ACCOUNT_ID NVARCHAR(100) NULL,
        CATO_SITE_IDS NVARCHAR(MAX) NULL,
        SITE24X7_ENDPOINT NVARCHAR(500) NULL,
        SITE24X7_ACCESS_TOKEN NVARCHAR(500) NULL,
        SOLARWINDS_ENDPOINT NVARCHAR(500) NULL,
        SOLARWINDS_USERNAME NVARCHAR(255) NULL,
        SOLARWINDS_PASSWORD NVARCHAR(500) NULL,
        createdAt DATETIME2 NOT NULL,
        updatedAt DATETIME2 NOT NULL,
        CONSTRAINT FK_NexusDataSources_NexusUsers
            FOREIGN KEY (ownerUniqueID) REFERENCES dbo.NexusUsers(uniqueID)
    )
END

IF COL_LENGTH('dbo.NexusDataSources', 'UniqueID') IS NULL
   AND COL_LENGTH('dbo.NexusDataSources', 'datasourceID') IS NOT NULL
BEGIN
    EXEC sp_rename 'dbo.NexusDataSources.datasourceID', 'UniqueID', 'COLUMN'
END

IF COL_LENGTH('dbo.NexusDataSources', 'CATO_API_URL') IS NULL
    ALTER TABLE dbo.NexusDataSources ADD CATO_API_URL NVARCHAR(500) NULL

IF COL_LENGTH('dbo.NexusDataSources', 'CATO_API_KEY') IS NULL
    ALTER TABLE dbo.NexusDataSources ADD CATO_API_KEY NVARCHAR(500) NULL

IF COL_LENGTH('dbo.NexusDataSources', 'CATO_ACCOUNT_ID') IS NULL
    ALTER TABLE dbo.NexusDataSources ADD CATO_ACCOUNT_ID NVARCHAR(100) NULL

IF COL_LENGTH('dbo.NexusDataSources', 'CATO_SITE_IDS') IS NULL
    ALTER TABLE dbo.NexusDataSources ADD CATO_SITE_IDS NVARCHAR(MAX) NULL

IF COL_LENGTH('dbo.NexusDataSources', 'SITE24X7_ENDPOINT') IS NULL
    ALTER TABLE dbo.NexusDataSources ADD SITE24X7_ENDPOINT NVARCHAR(500) NULL

IF COL_LENGTH('dbo.NexusDataSources', 'SITE24X7_ACCESS_TOKEN') IS NULL
    ALTER TABLE dbo.NexusDataSources ADD SITE24X7_ACCESS_TOKEN NVARCHAR(500) NULL

IF COL_LENGTH('dbo.NexusDataSources', 'SOLARWINDS_ENDPOINT') IS NULL
    ALTER TABLE dbo.NexusDataSources ADD SOLARWINDS_ENDPOINT NVARCHAR(500) NULL

IF COL_LENGTH('dbo.NexusDataSources', 'SOLARWINDS_USERNAME') IS NULL
    ALTER TABLE dbo.NexusDataSources ADD SOLARWINDS_USERNAME NVARCHAR(255) NULL

IF COL_LENGTH('dbo.NexusDataSources', 'SOLARWINDS_PASSWORD') IS NULL
    ALTER TABLE dbo.NexusDataSources ADD SOLARWINDS_PASSWORD NVARCHAR(500) NULL

IF OBJECT_ID('dbo.NexusSite24x7Metrics', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.NexusSite24x7Metrics (
        metricID UNIQUEIDENTIFIER NOT NULL PRIMARY KEY,
        datasourceID UNIQUEIDENTIFIER NOT NULL,
        monitorID NVARCHAR(100) NULL,
        hostName NVARCHAR(150) NOT NULL,
        metricName NVARCHAR(100) NOT NULL,
        metricValue FLOAT NOT NULL,
        unit NVARCHAR(30) NOT NULL,
        status NVARCHAR(30) NOT NULL,
        recordedAt DATETIME2 NOT NULL,
        CONSTRAINT FK_NexusSite24x7Metrics_NexusDataSources
            FOREIGN KEY (datasourceID) REFERENCES dbo.NexusDataSources(UniqueID) ON DELETE CASCADE
    )
END

IF COL_LENGTH('dbo.NexusSite24x7Metrics', 'monitorID') IS NULL
    ALTER TABLE dbo.NexusSite24x7Metrics ADD monitorID NVARCHAR(100) NULL

IF NOT EXISTS (
    SELECT 1
    FROM sys.indexes
    WHERE name = 'IX_NexusSite24x7Metrics_Latest'
      AND object_id = OBJECT_ID('dbo.NexusSite24x7Metrics')
)
    CREATE INDEX IX_NexusSite24x7Metrics_Latest
ON dbo.NexusSite24x7Metrics (datasourceID, monitorID, metricName, recordedAt DESC)
INCLUDE (hostName, metricValue, unit, status)



IF NOT EXISTS (
    SELECT 1
    FROM sys.indexes
    WHERE name = 'IX_NexusSite24x7Metrics_Retention'
      AND object_id = OBJECT_ID('dbo.NexusSite24x7Metrics')
)
    CREATE INDEX IX_NexusSite24x7Metrics_Retention
    ON dbo.NexusSite24x7Metrics (recordedAt)
