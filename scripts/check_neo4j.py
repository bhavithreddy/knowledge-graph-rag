
import os

from dotenv import load_dotenv
from neo4j import GraphDatabase

load_dotenv()


def check_neo4j_connection():

    uri = os.getenv("NEO4J_URI")
    username = os.getenv("NEO4J_USERNAME")
    password = os.getenv("NEO4J_PASSWORD")
    database = os.getenv("NEO4J_DATABASE", "neo4j")

    if not all([uri, username, password]):
        raise ValueError("Neo4j environment variables are missing")

    driver = GraphDatabase.driver(
        uri,
        auth=(username, password)
    )

    try:
        driver.verify_connectivity()

        result = driver.execute_query(
            """
            RETURN
                "Knowledge Graph RAG" AS project,
                "Connected Successfully" AS status
            """,
            database_=database
        )

        print("Neo4j connection successful!")

        for record in result.records:
            print("Project:", record["project"])
            print("Status:", record["status"])

    finally:
        driver.close()


if __name__ == "__main__":
    check_neo4j_connection()
