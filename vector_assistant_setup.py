from fastapi import FastAPI
from openai import OpenAI
import os
from dotenv import load_dotenv
load_dotenv()
app = FastAPI()
api_key = os.getenv("OPENAI_API_KEY")
client = OpenAI(api_key=api_key)

TECH_TO_STORE = {
    "react": "Front-end",
    "python": "Programming",
    "golang": "Programming"
}

TECH_TO_FILE = {
    "react": "./formatted_output_react.json",
    "python": "./formatted_output_python.json",
    "golang": "./formatted__golang_output.json"
}

TECH_TO_ASSISTANT = {
    "react": "Question Generative AI Front-end",
    "python": "Question Generative AI Programming",
    "golang": "Question Generative AI Programming"
}

def get_or_create_vector_store(store_name):
    stores = client.beta.vector_stores.list()

    for vs in stores.data:
        if vs.name == store_name:
            return vs.id

    # create if not exists
    vs = client.beta.vector_stores.create(name=store_name)
    return vs.id


def file_already_uploaded(vector_store_id, filename):
    files = client.beta.vector_stores.files.list(vector_store_id)

    for f in files.data:
        file_info = client.files.retrieve(f.id)
        if file_info.filename == filename:
            return True

    return False


def create_or_get_assistant(name):
    assistants = client.beta.assistants.list()
    for asst in assistants.data:
        if asst.name == name:
            return asst.id
    asst = client.beta.assistants.create(
        name=name,
        instructions="You are a Question Gen AI",
        model="gpt-4o-mini",
        tools=[{"type": "file_search"}]
    )
    return asst.id

def update_assistant_tools(assistant_id, vector_store_id):
   client.beta.assistants.update(
      assistant_id,
      tool_resources={"file_search": {"vector_store_ids": [vector_store_id]}},
      tools =
      [
              {"type": "file_search"},
              {
                  "type": "function",
                  "function": {
                      "name": "format_mcqs",
                      "description": "Format multiple MCQs in a single structured object",
                      "parameters": {
                          "type": "object",
                          "properties": {
                              "mcq_set": {
                                  "type": "object",
                                  "properties": {
                                      #category
                                      "technology": {
                                          "type": "string",
                                          "description": "The technology of the MCQ set"
                                      },
                                      #tags
                                      "concepts": {
                                            "type": "array",
                                            "description": "List of concepts covered in the questions",
                                            "items": {
                                                "type": "string",
                                                "description": "Individual concept or topic area"
                                            }
                                      },
                                        "difficulty": {  # Added difficulty level
                                            "type": "string",
                                            "description": "The difficulty level of the questions (e.g., easy, medium, hard)"
                                        },
                                      "total_questions": {
                                          "type": "integer",
                                          "description": "Total number of questions in the set"
                                      },
                                      "questions": {
                                          "type": "array",
                                          "description": "Array of individual question objects",
                                          "items": {
                                              "type": "object",
                                              "properties": {
                                                  "id": {
                                                      "type": "integer",
                                                      "description": "Unique identifier for the question"
                                                  },
                                                  "question": {
                                                      "type": "string",
                                                      "description": "The question text"
                                                  },
                                                  "choices": {
                                                      "type": "array",
                                                      "description": "Array of answer choices",
                                                      "items": {
                                                          "type": "string",
                                                          "description": "A single answer choice"
                                                      },
                                                      "minItems": 4,
                                                      "maxItems": 4
                                                  },
                                                    "correct_answer": {  # Updated from 'correct_answer' to 'correct_answer_index'
                                                    "type": "integer",
                                                    "description": "The index of the correct answer (0-based)",
                                                    "minimum": 0,
                                                    "maximum": 3
                                                },
                                                    "weightage":{
                                                      "type": "integer",
                                                      "description": "weightage of the question based on the difficulty level also",
                                                        "minimum": 1,
                                                        "maximum": 3
                                                  },
                                              "tags": {  # Added the 'tags' field
                                                    "type": "array",
                                                    "description": "List of concepts covered in the question",
                                                    "items": {
                                                        "type": "string",
                                                        "description": "Individual concept or topic area"
                                                    }
                                                },
                                              },
                                              "required": ["id", "question", "choices", "correct_answer","weightage","tags",],
                                              "additionalProperties": False
                                          }
                                      }
                                  },
                                  "required": ["total_questions", "questions","difficulty","concepts","technology"],
                                  "additionalProperties": False
                              }
                          },
                          "required": ["mcq_set"],
                          "additionalProperties": False
                      }
                  }
              }
          ],
    )

@app.get("/assistant/{assistant_id}")
def get_assistant(assistant_id: str):
    """
    Fetch an assistant by ID
    """
    try:
        assistant = client.beta.assistants.retrieve(assistant_id)
        return {
            "assistant_id": assistant.id,
            "name": assistant.name,
            "status": assistant.status,
            "instructions": assistant.instructions,
            "tools": assistant.tools,
            "created_at": assistant.created_at
        }
    except Exception as e:
        return {"error": str(e)}

@app.post("/upload/{tech}")
def upload_vector_store(tech: str):
    tech = tech.lower()

    if tech not in TECH_TO_STORE:
        return {"error": "Invalid tech"}

    store_name = TECH_TO_STORE[tech]
    file_path = TECH_TO_FILE[tech]

    # 1. Get or create vector store
    vector_store_id = get_or_create_vector_store(store_name)

    filename = os.path.basename(file_path)

    # 2. Check if file already uploaded
    if file_already_uploaded(vector_store_id, filename):
        print(f"File already exists, skipping upload...vector_store_id{vector_store_id}")
    else:
         # 3. Upload file
            with open(file_path, "rb") as f:
                file_batch = client.beta.vector_stores.file_batches.upload_and_poll(
                    vector_store_id=vector_store_id,
                    files=[f]
                )
    assistant_name = TECH_TO_ASSISTANT[tech]
    assistant_id = create_or_get_assistant(assistant_name)
    update_assistant_tools(assistant_id, vector_store_id)
    print(f"{tech} setup done: Assistant {assistant_id}, VectorStore {vector_store_id}")

    return {
        "message": "File uploaded successfully",
        "vector_store_id": vector_store_id,
        "assistant_id":assistant_id
    }