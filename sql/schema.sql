-- GradCheck SU 데이터베이스 생성 스크립트 (SQL Server 2019)
-- 개인 성적과 이수 현황은 포함하지 않는다. 현재값은 모두 0에서 시작한다.

IF DB_ID(N'univ_calc') IS NULL
    CREATE DATABASE univ_calc;
GO

USE univ_calc;
GO

SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
GO

-- 과목 사전
CREATE TABLE dbo.SubjectCatalog (
    SubjectCode VARCHAR(20) NOT NULL UNIQUE,
    SubjectName NVARCHAR(100) NOT NULL PRIMARY KEY,
    Category NVARCHAR(50) NOT NULL,
    Credit INT NOT NULL
);

-- 수강 내역
CREATE TABLE dbo.CourseHistory (
    HistoryID INT IDENTITY(1,1) NOT NULL PRIMARY KEY,
    SubjectName NVARCHAR(100) NOT NULL,
    TakenYear INT NOT NULL,
    Semester NVARCHAR(20) NOT NULL,
    IsCompleted BIT NOT NULL,
    AutoCategory NVARCHAR(50) NULL,
    AutoCredit INT NULL,
    CONSTRAINT FK_CourseHistory_SubjectCatalog
        FOREIGN KEY (SubjectName) REFERENCES dbo.SubjectCatalog (SubjectName),
    CONSTRAINT UQ_CourseHistory_Subject_Year_Semester
        UNIQUE (SubjectName, TakenYear, Semester)
);

-- 졸업 기준 학점
CREATE TABLE dbo.GraduationRule (
    RuleID INT IDENTITY(1,1) NOT NULL PRIMARY KEY,
    TrackType NVARCHAR(50) NOT NULL,
    Category NVARCHAR(50) NOT NULL,
    RequiredCredit INT NOT NULL,
    CONSTRAINT UQ_GraduationRule_Track_Category UNIQUE (TrackType, Category)
);

-- 비교과 영역별 이수 현황
CREATE TABLE dbo.NonSubjectAreaStatus (
    AreaID INT IDENTITY(1,1) NOT NULL PRIMARY KEY,
    AreaName NVARCHAR(50) NOT NULL UNIQUE,
    RequiredProgramCount INT NOT NULL,
    CompletedProgramCount INT NOT NULL,
    IsCompleted BIT NOT NULL,
    UpdatedAt DATETIME NULL DEFAULT (GETDATE())
);

-- CUKI 마일리지 현황
CREATE TABLE dbo.CukiMileageStatus (
    MileageID INT IDENTITY(1,1) NOT NULL PRIMARY KEY,
    RequiredMileage INT NOT NULL,
    CurrentMileage INT NOT NULL,
    IsCompleted BIT NOT NULL,
    UpdatedAt DATETIME NULL DEFAULT (GETDATE())
);
GO

CREATE TRIGGER dbo.trg_Autofill
ON dbo.CourseHistory
AFTER INSERT
AS
BEGIN
    SET NOCOUNT ON;

    UPDATE CH
    SET
        CH.AutoCategory = SC.Category,
        CH.AutoCredit = SC.Credit
    FROM dbo.CourseHistory AS CH
    INNER JOIN inserted AS I
        ON CH.HistoryID = I.HistoryID
    INNER JOIN dbo.SubjectCatalog AS SC
        ON I.SubjectName = SC.SubjectName;
END;
GO

CREATE PROCEDURE dbo.usp_CheckGraduation
    @TrackType NVARCHAR(50)
AS
BEGIN
    SET NOCOUNT ON;

    ;WITH CategoryCredit AS (
        SELECT
            R.Category,
            R.RequiredCredit,
            ISNULL(SUM(
                CASE
                    WHEN CH.IsCompleted = 1 THEN ISNULL(CH.AutoCredit, 0)
                    ELSE 0
                END
            ), 0) AS CurrentCredit
        FROM dbo.GraduationRule AS R
        LEFT JOIN dbo.CourseHistory AS CH
            ON R.Category = CH.AutoCategory
        WHERE R.TrackType = @TrackType
          AND R.Category <> N'전체'
        GROUP BY
            R.Category,
            R.RequiredCredit
    ),
    TotalCredit AS (
        SELECT
            N'전체' AS Category,
            R.RequiredCredit,
            ISNULL(SUM(
                CASE
                    WHEN CH.IsCompleted = 1 THEN ISNULL(CH.AutoCredit, 0)
                    ELSE 0
                END
            ), 0) AS CurrentCredit
        FROM dbo.GraduationRule AS R
        LEFT JOIN dbo.CourseHistory AS CH
            ON 1 = 1
        WHERE R.TrackType = @TrackType
          AND R.Category = N'전체'
        GROUP BY
            R.RequiredCredit
    ),
    Result AS (
        SELECT
            Category,
            RequiredCredit,
            CurrentCredit
        FROM TotalCredit

        UNION ALL

        SELECT
            Category,
            RequiredCredit,
            CurrentCredit
        FROM CategoryCredit
    )
    SELECT
        Category AS 구분,
        RequiredCredit AS 목표학점,
        CurrentCredit AS 현재학점,

        CASE
            WHEN Category = N'일반선택' THEN 0
            WHEN RequiredCredit - CurrentCredit < 0 THEN 0
            ELSE RequiredCredit - CurrentCredit
        END AS 부족학점,

        CASE
            WHEN Category = N'일반선택' THEN N'참고'
            WHEN CurrentCredit >= RequiredCredit THEN N'충족'
            ELSE CONCAT(
                CASE
                    WHEN RequiredCredit - CurrentCredit < 0 THEN 0
                    ELSE RequiredCredit - CurrentCredit
                END,
                N'학점 부족'
            )
        END AS 상태
    FROM Result
    ORDER BY
        CASE
            WHEN Category = N'전체' THEN 1
            WHEN Category = N'전공' THEN 2
            WHEN Category = N'복수전공' THEN 3
            WHEN Category = N'교양' THEN 4
            WHEN Category = N'일반선택' THEN 5
            ELSE 99
        END;
END;
GO

CREATE PROCEDURE dbo.usp_CheckNonSubject
AS
BEGIN
    SET NOCOUNT ON;

    SELECT
        AreaName AS 구분,
        RequiredProgramCount AS 목표값,
        CompletedProgramCount AS 현재값,
        CASE
            WHEN RequiredProgramCount - CompletedProgramCount < 0 THEN 0
            ELSE RequiredProgramCount - CompletedProgramCount
        END AS 부족값,
        CASE
            WHEN IsCompleted = 1 THEN N'충족'
            ELSE CONCAT(
                CASE
                    WHEN RequiredProgramCount - CompletedProgramCount < 0 THEN 0
                    ELSE RequiredProgramCount - CompletedProgramCount
                END,
                N'개 부족'
            )
        END AS 상태
    FROM dbo.NonSubjectAreaStatus

    UNION ALL

    SELECT
        N'CUKI 마일리지' AS 구분,
        RequiredMileage AS 목표값,
        CurrentMileage AS 현재값,
        CASE
            WHEN RequiredMileage - CurrentMileage < 0 THEN 0
            ELSE RequiredMileage - CurrentMileage
        END AS 부족값,
        CASE
            WHEN IsCompleted = 1 THEN N'충족'
            ELSE CONCAT(
                CASE
                    WHEN RequiredMileage - CurrentMileage < 0 THEN 0
                    ELSE RequiredMileage - CurrentMileage
                END,
                N'점 부족'
            )
        END AS 상태
    FROM dbo.CukiMileageStatus;
END;
GO

-- 기본 졸업 기준
INSERT INTO dbo.GraduationRule (TrackType, Category, RequiredCredit) VALUES
    (N'복수전공', N'전체', 130),
    (N'복수전공', N'전공', 36),
    (N'복수전공', N'교양', 40),
    (N'복수전공', N'일반선택', 0),
    (N'복수전공', N'복수전공', 36),
    (N'단수전공', N'전체', 130),
    (N'단수전공', N'전공', 70),
    (N'단수전공', N'교양', 40),
    (N'단수전공', N'일반선택', 0);

INSERT INTO dbo.NonSubjectAreaStatus (AreaName, RequiredProgramCount, CompletedProgramCount, IsCompleted) VALUES
    (N'민주시민', 1, 0, 0),
    (N'창의인재', 1, 0, 0),
    (N'실용인', 1, 0, 0);

INSERT INTO dbo.CukiMileageStatus (RequiredMileage, CurrentMileage, IsCompleted) VALUES
    (150, 0, 0);
GO
