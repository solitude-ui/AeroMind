from fastapi import FastAPI

app = FastAPI(
    title="AeroMind API",
    description="AI-powered Flight Chatbot Backend",
    version="1.0.0"
)

@app.get("/")
def home():
    return {"message": "Welcome to AeroMind Flight Chatbot API"}
