from langchain_text_splitters import RecursiveCharacterTextSplitter
from config import CHUNK_SIZE, CHUNK_OVERLAP

def split_text(text):
    # Preserve common resume section headings in chunk boundaries where possible.
    sections = [
        "Experience", "Work Experience", "Education", "Skills",
        "Projects", "Certifications", "Summary", "Profile"
    ]

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        separators=["\n\n", "\n", ". ", " ", ""]
    )
    return splitter.split_text(text)
