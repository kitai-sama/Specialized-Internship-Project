IF DB_ID(N'docconvert_db') IS NULL
BEGIN
    CREATE DATABASE docconvert_db;
END
GO

USE docconvert_db;
GO

IF OBJECT_ID(N'dbo.users', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.users (
        id INT IDENTITY(1,1) PRIMARY KEY,
        full_name NVARCHAR(100) NOT NULL,
        email VARCHAR(120) NOT NULL UNIQUE,
        password_hash VARCHAR(255) NOT NULL,
        created_at DATETIME2 DEFAULT SYSDATETIME()
    );
END
GO

IF OBJECT_ID(N'dbo.conversion_history', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.conversion_history (
        id INT IDENTITY(1,1) PRIMARY KEY,
        user_id INT NOT NULL,
        mode VARCHAR(30) NOT NULL,
        original_filename NVARCHAR(255) NOT NULL,
        output_filename NVARCHAR(255) NOT NULL,
        file_size_bytes BIGINT NOT NULL DEFAULT 0,
        status VARCHAR(20) NOT NULL DEFAULT 'success',
        created_at DATETIME2 DEFAULT SYSDATETIME(),
        CONSTRAINT fk_history_user
            FOREIGN KEY (user_id) REFERENCES dbo.users(id)
            ON DELETE CASCADE
    );

    CREATE INDEX idx_history_user_created
        ON dbo.conversion_history(user_id, created_at DESC);
END
GO