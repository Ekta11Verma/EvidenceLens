import sqlite3
from datetime import datetime
import json
import re
import csv


DATABASE_NAME= "evidencelens_evaluation.db"

def get_connection():
    """Creates a connection to the SQLite databse"""
    return sqlite3.connect(DATABASE_NAME)

def current_timestamp():
    return datetime.now().isoformat(timespec="seconds")

def save_consent(participant_id, agreed_all_points):
    """Saves participant consent before the study begins."""
    initialise_database()

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        INSERT OR REPLACE INTO consent (
            created_at,
            participant_id,
            agreed_all_points
        )
        VALUES (?, ?, ?)
        """,
        (
            current_timestamp(),
            participant_id,
            int(agreed_all_points),
        ),
    )

    connection.commit()
    connection.close()

def initialise_database():
    """Creates the required database tabled if they do not aready exist"""
    connection = get_connection()
    cursor= connection.cursor()
    cursor.execute("""
                    CREATE TABLE IF NOT EXISTS consent (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    participant_id TEXT NOT NULL UNIQUE,
                    agreed_all_points INTEGER NOT NULL)
                    """)
    cursor.execute("""
                   CREATE TABLE IF NOT EXISTS participant_background(
                   id INTEGER PRIMARY KEY AUTOINCREMENT,
                   participant_id TEXT NOT NULL,
                   age INTEGER,
                   tech_background TEXT,
                   source_checking_frequency TEXT,
                   online_reliability_confidence INTEGER,
                   used_fact_checking_tool TEXT,
                   used_ai_tool TEXT,
                   created_at TEXT NOT NULL)  
                   """)
    cursor.execute("""
                   CREATE TABLE IF NOT EXISTS claim_results(
                   id INTEGER PRIMARY KEY AUTOINCREMENT,
                   participant_id TEXT NOT NULL,
                   claim_id TEXT NOT NULL,
                   claim_text TEXT NOT NULL,
                   claim_type TEXT NOT NULL,
                   expected_category TEXT,
                   system_outcome TEXT NOT NULL, 
                   explaination TEXT,
                   evidence_json TEXT,
                   created_at TEXT NOT NULL)  
                   """)
    cursor.execute("""
                   CREATE TABLE IF NOT EXISTS task_feedback(
                   id INTEGER PRIMARY KEY AUTOINCREMENT,
                   participant_id TEXT NOT NULL,
                   claim_id TEXT NOT NULL,
                   claim_text TEXT NOT NULL,
                   expected_category TEXT,
                   system_outcome TEXT NOT NULL,
                   evidence_useful TEXT NOT NULL,
                   outcome_clear INTEGER NOT NULL,
                   source_links_helpful INTEGER NOT NULL,
                   trust_system INTEGER NOT NULL, 
                   comment TEXT,
                   created_at TEXT NOT NULL)  
                   """)
    connection.commit()
    connection.close()

def save_participant_background(
        participant_id,
        age,
        tech_background,
        source_checking_frequency,
        online_reliability_confidence,
        used_fact_checking_tool,
        used_ai_tool
        ):
    """saves the participants short pre-study background ans"""
    connection=get_connection()
    cursor=connection.cursor()
    cursor.execute("""
        INSERT OR REPLACE INTO participant_background(
                   participant_id,
                   age,
                   tech_background,
                   source_checking_frequency,
                   online_reliability_confidence,
                   used_fact_checking_tool,
                   used_ai_tool,
                   created_at)
                   VALUES(?,?,?,?,?,?,?,?)
    """,(
        participant_id,
                   age,
                   tech_background,
                   source_checking_frequency,
                   online_reliability_confidence,
                   used_fact_checking_tool,
                   used_ai_tool,
                   datetime.now().isoformat(timespec="seconds")

    ))
    connection.commit()
    connection.close()

def save_claim_result(
        participant_id,
        claim_id,
        claim_text,
        claim_type ,
        expected_category,
        system_outcome , 
        explaination,
        evidence
        ):
    """saves the system result for a checked claim"""
    connection=get_connection()
    cursor=connection.cursor()
    cursor.execute( """
        INSERT INTO claim_results(
                    participant_id,
                    claim_id,                   
                    claim_text,
                    claim_type ,
                    expected_category,
                    system_outcome , 
                    explaination,
                    evidence_json,
                    created_at
                   )
        VALUES (?,?,?,?,?,?,?,?,?)
        """, (
        participant_id,
        claim_id,
        claim_text,
        claim_type ,
        expected_category,
        system_outcome , 
        explaination,
        json.dumps(evidence),
        datetime.now().isoformat(timespec="seconds")
    ))

    connection.commit()
    connection.close()

def save_task_feedback(
        participant_id ,
        claim_id,
        claim_text ,
        expected_category,
        system_outcome ,
        evidence_useful,
        outcome_clear,
        source_links_helpful ,
        trust_system , 
        comment
        ):
    """saves the participants feedback after a claim"""
    connection=get_connection()
    cursor=connection.cursor()
    cursor.execute("""
        INSERT INTO task_feedback(
                   participant_id ,
                   claim_id,
                    claim_text ,
                   expected_category,
                    system_outcome ,
                    evidence_useful,
                    outcome_clear,
                    source_links_helpful ,
                    trust_system , 
                    comment,
                   created_at)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?)
    """,(
        participant_id ,
        claim_id,
        claim_text ,
        expected_category,
        system_outcome ,
        evidence_useful,
        outcome_clear,
        source_links_helpful ,
        trust_system , 
        comment,
        datetime.now().isoformat(timespec="seconds")

    ))
    connection.commit()
    connection.close()

def get_claim_history(participant_id):
    """Gets claim history for the current participant"""
    connection=get_connection()
    cursor=connection.cursor()
    cursor.execute("""
    SELECT claim_id,claim_text,system_outcome,created_at
    FROM claim_results
    WHERE participant_id=?
    ORDER BY id DESC
    """,(participant_id,))

    rows=cursor.fetchall()
    connection.close()

    return [
        {
            "claim_id":row[0],
            "claim": row[1],
            "outcome": row[2],
            "created at":row[3]
        }
        for row in rows
    ]

import csv
def get_all_rows(table_name):
    connection=get_connection()
    cursor=connection.cursor()
    cursor.execute(f"SELECT * FROM {table_name}")
    columns=[description[0] for description in cursor.description]
    rows= cursor.fetchall()
    connection.close()
    return columns,rows

def export_table_to_csv(table_name,output_path):
    columns,rows= get_all_rows(table_name)
    with open(output_path,"w",newline="",encoding="utf-8")as csv_file:
        writer=csv.writer(csv_file)
        writer.writerow(columns)
        writer.writerows(rows)
    return output_path

def get_next_self_claim_id(participant_id):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT claim_id
        FROM claim_results
        WHERE participant_id = ?
        AND claim_id LIKE 'SELF%'
    """, (participant_id,))

    rows = cursor.fetchall()
    connection.close()

    numbers = []

    for row in rows:
        claim_id = row[0]
        match = re.fullmatch(r"SELF(\d+)", claim_id)
        if match:
            numbers.append(int(match.group(1)))

    next_number = max(numbers, default=0) + 1
    return f"SELF{next_number:02d}"