"""
AI Website Summarizer

A Gradio application that extracts website content
and generates concise summaries using LangChain and OpenAI.

"""
import os
import gradio as gr
import logging
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from dotenv import load_dotenv
from src.scraper import fetch_website_contents
from src.logging_config import configure_logging
from src.exceptions import InvalidURLError, WebsiteFetchError
from openai import (
    APIConnectionError,
    APIError,
    AuthenticationError,
    BadRequestError,
    RateLimitError
)

# --------------------------------------------------
# Application Configuration
# --------------------------------------------------

# Load environment variables from the .env file.
load_dotenv()

# Configure application-wide logging.
configure_logging()

logger = logging.getLogger(__name__)

def get_max_input_chars():
    """
    Read and validate the maximum website content length.

    Defaults to 10000 characters if the environment
    variable is missing or invalid.
    """
    try:
        value = int(os.getenv("MAX_INPUT_CHARS", "10000"))

        if value <= 0:
            raise ValueError("MAX_INPUT_CHARS must be positive.")

        return value

    except ValueError:
        logger.warning(
            "Invalid MAX_INPUT_CHARS configuration. Using default: 10000."
        )
        return 10000

MAX_INPUT_CHARS = get_max_input_chars()


# --------------------------------------------------
# LangChain Configuration
# --------------------------------------------------


# Define instructions for generating concise website summaries.
prompt = ChatPromptTemplate.from_template("""
Give a short, friendly summary of the following website.

Instructions:
- Use simple and clear language.
- Focus on the most important information.
- Avoid unnecessary details.

Website content:
{website}
""")

api_key = os.getenv("GROQ_API_KEY")
model = os.getenv("GROQ_MODEL")
base_url = os.getenv("GROQ_BASE_URL")

# Initialize the OpenAI-hosted language model
model = ChatOpenAI(
    api_key=api_key,
    base_url=base_url,
    model = model,
    temperature = 1,
    max_tokens=250
    )

# Parse the model response into a plain string.
parser = StrOutputParser()

# Compose the prompt, model, and output parser into a chain.
chain = prompt | model | parser


# --------------------------------------------------
# Website Summarization
# --------------------------------------------------

def summarize(url):  
    """
    Fetch website content and generate an AI-powered summary.

    Args:
        url (str): Website URL provided by the user.

    Returns:
        str: Generated website summary or a user-friendly error message.
    """ 

    logger.info("Website summarization request received.")

    
    try:
        # Validate user input.
        if not url or not url.strip():
            logger.warning("Empty website URL received.")
            return "Please enter a website URL."

        url = url.strip()

        # Extract textual content from the requested website.
        website_content = fetch_website_contents(url)

        if not website_content or not website_content.strip():
            logger.warning("No extractable content found on the website.")
            return "Unable to extract content from this website."

        logger.info(
            "Website content fetched successfully. Character count: %d",
            len(website_content)
        )
        # Restrict input size to reduce the risk of context-length errors.
        # Note: This keeps the first MAX_INPUT_CHARS characters.   

        website_content = website_content[:MAX_INPUT_CHARS]

        logger.info(
            "Website content prepared for summarization. Character count: %d",
            len(website_content)
        )
        
        # Generate the summary using the LangChain pipeline.
        summary = chain.invoke({"website": website_content})

        logger.info("Website summary generated successfully.")

        return summary

    # Handle URL validation failures.
    except InvalidURLError:
        logger.warning("Invalid website URL provided.")
        return "Invalid URL. Please enter a valid public website URL."

    # Handle website fetching and scraping failures.
    except WebsiteFetchError:
        logger.warning("Unable to fetch website content.")
        return "Unable to fetch this website. Please try another URL."

    # Handle OpenAI authentication failures.
    except AuthenticationError:
        logger.error("OpenAI API authentication failed.")
        return "AI service authentication failed. Please check the API configuration."

    # Handle API rate-limit errors.
    except RateLimitError:
        logger.warning("OpenAI API rate limit exceeded.")
        return "AI service is currently busy. Please try again later."

    # Handle invalid API requests and context-length errors.
    except BadRequestError as error:

        if "context_length_exceeded" in str(error):
            logger.warning("Model context length exceeded.")
            return "Website content is too large to summarize. Please try another website."

        logger.exception("Invalid request sent to OpenAI API.")
        return "Unable to process the website content."

    # Handle API connection failures.
    except APIConnectionError:
        logger.exception("Failed to connect to OpenAI API.")
        return "Unable to connect to the AI service. Please try again."

    # Handle other OpenAI API failures.
    except APIError:
        logger.exception("OpenAI API error occurred.")
        return "AI service encountered an error. Please try again later."

    # Handle unexpected application errors.
    except Exception:
        logger.exception("Unexpected error during website summarization.")
        return "Something went wrong while generating the summary."


# --------------------------------------------------
# Gradio User Interface
# --------------------------------------------------

app = gr.Interface(
    fn=summarize,

    inputs=gr.Textbox(
        label="Website URL",
        placeholder="https://example.com",
        lines=1
    ),

    outputs=gr.Markdown(
        label="Summary"
    ),

    title="AI Website Summarizer",
    description="Enter a website URL to generate a concise AI-powered summary."
)

if __name__ == "__main__":
    logger.info("Starting AI Website Summarizer.")

    app.launch(share=True)
