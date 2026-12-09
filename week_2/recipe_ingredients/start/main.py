import json
import os
from pprint import pprint
from typing import List
from openai import OpenAI
from pydantic import BaseModel, Field


class Ingredient(BaseModel):
    """
    Structured representation of a single recipe ingredient.
    """
    amount: float = Field(description="Numeric quantity of the ingredient")
    unit: str = Field(description="Unit of measurement (e.g., 'cups', 'tablespoons', 'oz', 'tsp')")
    name: str = Field(description="Name of the ingredient")


class Recipe(BaseModel):
    """
    Use this model when working with complete cooking recipes.
    """
    title: str = Field(description="Name of the recipe")
    ingredients: List[Ingredient] = Field(description="List of ingredients needed for the recipe")
    instructions: List[str] = Field(description="Step-by-step instructions to prepare the recipe")


def get_recipe_from_text(recipe_text: str) -> Recipe:
    """
    Convert recipe text into a structured Recipe object using DeepSeek.
    """
    client = OpenAI(
        api_key=os.environ["DEEPSEEK_API_KEY"],
        base_url="https://api.deepseek.com",
    )

    schema = json.dumps(Recipe.model_json_schema(), indent=2)
    response = client.chat.completions.create(
        model="deepseek-chat",
        messages=[
            {
                "role": "system",
                "content": f"Extract the recipe into a JSON object matching this schema:\n{schema}",
            },
            {
                "role": "user",
                "content": f"Convert this recipe into the specified JSON format:\n\n{recipe_text}",
            },
        ],
        response_format={"type": "json_object"},
        temperature=0,
    )

    return Recipe.model_validate_json(response.choices[0].message.content)

# Example usage
if __name__ == "__main__":
    # Read recipe text from file
    
    script_dir = os.path.dirname(os.path.abspath(__file__))
    recipe_path = os.path.join(script_dir, "mac_and_cheese_recipe.txt")
    with open(recipe_path, "r") as file:
        recipe_text = file.read()

    # Get structured recipe
    recipe = get_recipe_from_text(recipe_text)
    
    # Print results
    pprint(recipe.ingredients[0])
    # pprint(recipe) # to see the whole object