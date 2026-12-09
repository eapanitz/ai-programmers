import json
import os
from openai import OpenAI
from langsmith.evaluation import evaluate

# Initialize the DeepSeek client via OpenAI-compatible SDK (uses DEEPSEEK_API_KEY from environment)
client = OpenAI(
    api_key=os.environ["DEEPSEEK_API_KEY"],
    base_url="https://api.deepseek.com",
)

# Dataset name in LangSmith (already uploaded)
dataset_name = "news_dataset_class"

# System prompt for extraction
SYSTEM_PROMPT = """Extract information from the news into a dictionary. 
The dictionary keys are company_name, date_of_transaction, amount, product_service, location. 
Make sure the output is in proper JSON with double quotes around the keys and values. 
For all dates, use the following format: mm-dd-yyyy."""

def make_call_to_llm(input):
    # Extract the input content from the dataset item
    user_content = input["news"] if isinstance(input, dict) else input
    
    # Create the message array for the API call
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_content}
    ]
    
    # Call the DeepSeek API
    response = client.chat.completions.create(
        model="deepseek-chat",
        messages=messages,
        temperature=0,
        response_format={"type": "json_object"},
    )
    
    # Extract the output from the response
    output = response.choices[0].message.content
    
    return {"output": output}

# llm_result is the result of the make_call_to_llm call
# It contains the model's response that we'll compare against the expected output
def perform_eval(llm_result, dataset_item):
    try:
        # Parse the model's output
        raw_llm = llm_result.outputs['output']
        llm_output = raw_llm if isinstance(raw_llm, dict) else json.loads(raw_llm)
        
        # Parse the expected output
        raw_expected = dataset_item.outputs['output']
        expected_output = raw_expected if isinstance(raw_expected, dict) else json.loads(raw_expected)
        
        # Extract score from response
        # For a simpler implementation, let's manually calculate the score
        total_keys = len(expected_output)
        correct_keys = sum(1 for key in expected_output if key in llm_output and llm_output[key] == expected_output[key])
        score = correct_keys / total_keys if total_keys > 0 else 0
        
        return {"score": score}
    except json.JSONDecodeError:
        # Handle the case where JSON parsing fails
        return {"score": 0.0}

# Evaluate the target task
if __name__ == "__main__":
    experiment_results = evaluate(
        make_call_to_llm,
        data=dataset_name,
        evaluators=[perform_eval],
        experiment_prefix="news_extraction_homework",
    )