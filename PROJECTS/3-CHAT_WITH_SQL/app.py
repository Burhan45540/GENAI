import os
import streamlit as st
from dotenv import load_dotenv
load_dotenv()
from langchain_community.utilities import SQLDatabase
from sqlalchemy import create_engine, URL , event , text
from langchain_groq import ChatGroq

from langchain.agents import create_agent
from langchain.agents.middleware import SummarizationMiddleware
from langgraph.checkpoint.memory import InMemorySaver

from langchain_community.agent_toolkits import SQLDatabaseToolkit
import uuid

import pandas as pd
import re
from pathlib import Path




st.set_page_config(page_title="Chat with SQL Database",layout="wide")

groq_api_key=os.getenv("GROQ_API_KEY")
if not groq_api_key:
    st.error("GROQ_API_KEY is missing. Please check your .env file.")
    st.stop()
        
llm=ChatGroq(model="openai/gpt-oss-120b",
    temperature=0,
    api_key=groq_api_key
    )

#streamlit page config


st.title("🗄️ Chat with SQL Database")
st.write("Ask questions about your database using natural language.")


st.sidebar.title("Database Selection")


def reset_database_chat():
    keys_to_clear=[
        "chat_history",
        "agent",
        "db",
        "memory",
        "thread_id",
        "database_connection" 
    ]
    
    for key in keys_to_clear:
        st.session_state.pop(key,None)

database_type=st.sidebar.radio(
    "Choose Your Database: ",
    ["SQL Server","SQLite3"],
    key="database_type",
    on_change=reset_database_chat
)

if database_type=="SQL Server":
    st.sidebar.info("You selected Microsoft SQL Server.")
    
    st.sidebar.subheader("SQL Server Credentials")
    
    server=st.sidebar.text_input("Server Name",
                                 placeholder="e.g. localhost\\SQLEXPRESS")
    database=st.sidebar.text_input("Database Name",
                                   placeholder="e.g. company_db")
    
    username = st.sidebar.text_input(
        "Username",
        placeholder="Enter SQL username"
    )

    password = st.sidebar.text_input(
        "Password",
        type="password",
        placeholder="Enter SQL password"
    )
else:
    st.sidebar.info("You selected SQLite3")
    
    
    

#Database connection

def database_connection(database_type):
    
    if database_type=="SQLite3":
        
        db_path=Path("company.db").resolve()
        
        
        if not db_path.exists():
            raise FileNotFoundError( "company.db not found. Please run sqlite_database.py first.")
                
        db=SQLDatabase.from_uri(f"sqlite:///file:{db_path.as_posix()}?mode=ro&uri=true")
        
    else:
        
        if not all([server,database,username,password]):
            st.error("Please fill in all SQL Server credentials.")
            st.stop()
        
        driver=os.getenv("DB_DRIVER", "ODBC Driver 18 for SQL Server")
        
        connection_url=URL.create("mssql+pyodbc",
                                  username=username,
                                  password=password,
                                  host=server,
                                  database=database,
                                  
                                  query={
                                      "driver":str(driver),
                                      "TrustServerCertificate": "yes"
                                  }
                                  )
        engine=create_engine(connection_url)
        
        @event.listens_for(engine,"before_cursor_execute")
        def block_write_query(conn, cursor, statement, parameters, context, executemany):
            
            query=statement.strip()
            query=query.rstrip(";").strip()
            
            if ";" in query:
                raise PermissionError("Multiple SQL statements are not allowed.")
            
            if not re.match(r"^SELECT\b", query, re.IGNORECASE):
                raise PermissionError("Only SELECT queries are allowed.")
                
        
        db=SQLDatabase(engine=engine)
        
    return db


if st.button("Connect Database"):
    
    reset_database_chat()
    
    try:
        db=database_connection(database_type=database_type)
        
        st.session_state.tables=db.get_usable_table_names()
        
        
        toolkit=SQLDatabaseToolkit(db=db,llm=llm)
    
        memory=InMemorySaver()
        
        agent=create_agent(model=llm,tools=toolkit.get_tools(),
                           system_prompt="""
                           You are an expert SQL database assistant.

                            Rules:
                            1. Answer questions using the connected database.
                            2. CRITICAL FORMATTING RULES:
                                    - Never use $, ₹, €, or any currency symbol for salary.
                                    - Salary values must be displayed as plain numbers.
                                    - Round all decimal numbers to a maximum of 2 decimal places.
                                    - These rules must be followed in every response..
        
                            3. Only perform read-only SQL operations.
                            4. Use previous conversation context to understand follow-up questions.
                           """,
                           middleware=[
                               SummarizationMiddleware(
                               model=llm,trigger=("tokens",5000),keep=("messages",6)
                           )],
                           
                           checkpointer=memory
                           
                           
                           )
        
        
        st.session_state.db=db
        st.session_state.agent=agent
        st.session_state.memory = memory
        st.session_state.thread_id = str(uuid.uuid4())
        st.session_state.database_connection=database_type
        
        
        st.success(f"{database_type} connected successfully")
        
        
    
        
        st.success("SQL Agent created successfully!")
        
    except Exception as e:
        st.error(f"Database Connection Failed : {e}")
        


if "tables" in st.session_state:
    st.sidebar.subheader("Available Tables")

    for table in st.session_state.tables:
        st.sidebar.write(f"📋 {table}")  




if "chat_history" not in st.session_state:
    st.session_state.chat_history=[]
    

for index,message in enumerate(st.session_state.chat_history):
    
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        
        if message["role"]=="assitant" and message.get("sql_queries"):
            with st.expander("View SQL Query"):
                for query in message["sql_queries"]:
                    st.code(query,language="sql")
                    
        if message["role"] == "assistant" and message.get("query_results"):
            
            for i, result in enumerate(message["query_results"]):

                df = pd.DataFrame(
                    result["rows"],
                    columns=result["columns"]
                )

                st.dataframe(df, use_container_width=True)

                st.download_button(
                    label="Download CSV",
                    data=df.to_csv(index=False),
                    file_name=f"query_result_{index}_{i}.csv",
                    mime="text/csv",
                    key=f"download_{index}_{i}"
                )
        
        
        
user_question=st.chat_input("Ask a Question about your database...",
                            disabled="agent" not in st.session_state)


if user_question:
    
    with st.chat_message("user"):
        st.markdown(user_question)
        
    st.session_state.chat_history.append({
        "role":"user",
        "content":user_question
    }
        
    )
    
    
    with st.chat_message("assistant"):
        
        with st.spinner("Analyzing your database..."):
            
            
            try:
                
                response=st.session_state.agent.invoke({
                    "messages":[
                        {
                            "role":"user","content":user_question
                        }
                    ]
                },
                config={
                    "configurable":{
                        "thread_id":st.session_state.thread_id
                    }
                }
                )
                
                sql_queries=[]
                query_results=[]
                for message in response["messages"]:
                        for tool_call in getattr(message, "tool_calls", []):
                            if tool_call["name"] == "sql_db_query":
                                query = tool_call["args"].get("query")

                                if query:
                                    sql_queries.append(query)
                                    
                                    with st.session_state.db._engine.connect() as connection:

                                            df = pd.read_sql_query(
                                                    text(query),
                                                    connection
                                                )

                                            query_results.append({
                                                "columns": df.columns.tolist(),
                                                "rows": df.to_dict(orient="records")
                                            })
                
                answer=response["messages"][-1].content
                
                st.markdown(answer)
                
                if sql_queries:
                        with st.expander("View SQL Query"):
                            for query in sql_queries:
                                st.code(query, language="sql")
                                
                
                for i, result in enumerate(query_results):

                    df = pd.DataFrame(
                        result["rows"],
                        columns=result["columns"]
                    )

                    st.dataframe(df, use_container_width=True)

                    st.download_button(
                        label="Download CSV",
                        data=df.to_csv(index=False),
                        file_name=f"query_result_{i}.csv",
                        mime="text/csv",
                        key=f"current_download_{i}"
                    )

                
                st.session_state.chat_history.append({
                    "role":"assistant",
                    "content":answer,
                    "sql_queries":sql_queries,
                    "query_results":query_results
                })
                
            except Exception as e:
                st.error(f"Error : {e}")
            