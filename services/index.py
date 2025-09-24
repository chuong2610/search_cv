"""
Create Azure AI Search indexes:
 - items-index: text fields + semantic config + vector field + freshness profile
 - authors-index : text fields + semantic config + vector field
"""

import os
from azure.core.credentials import AzureKeyCredential
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    SearchIndex, SimpleField, SearchableField, SearchField, SearchFieldDataType,
    VectorSearch, HnswParameters, HnswAlgorithmConfiguration, VectorSearchProfile,
    SemanticSearch, SemanticConfiguration, SemanticField, SemanticPrioritizedFields,
    ScoringProfile, FreshnessScoringFunction, FreshnessScoringParameters
)
import traceback
from azure.core.exceptions import HttpResponseError
from dotenv import load_dotenv
load_dotenv()


def describe_field(f):
    info = {
        "py_type": type(f).__name__,
        "repr": repr(f),
    }
    for attr in ("name", "type", "key", "searchable", "filterable", "facetable", "sortable",
                    "analyzer_name", "vector_search_dimensions", "vector_search_profile_name"):
        try:
            info[attr] = getattr(f, attr)
        except Exception:
            info[attr] = None
    # try to dump __dict__ if available
    try:
        info["__dict__"] = dict(getattr(f, "__dict__", {}))
    except Exception:
        info["__dict__"] = None
    return info




def _log_detailed_error(hre):
    """Helper function to log detailed error information from HttpResponseError"""
    try:
        # Some HttpResponseError objects include .response or .error
        if hasattr(hre, 'response') and hre.response is not None:
            try:
                body = hre.response.text()
                print(f"Response body: {body}")
            except Exception:
                print("Unable to read hre.response.text()")
        if hasattr(hre, 'error') and hre.error is not None:
            print(f"Error model: {hre.error}")
        traceback.print_exc()
    except Exception:
        traceback.print_exc()


def create_indexes(reset: bool = True, verbose: bool = False) -> None:
    dim = int(os.getenv('EMBED_MODEL_DIMENSION', '1536')) 

    vector_search_definition = VectorSearch(
        algorithms=[
            HnswAlgorithmConfiguration(
                name="hnsw-cosine",
                parameters=HnswParameters(metric="cosine", m=16, ef_construction=400, ef_search=100),
            )
        ],
        profiles=[VectorSearchProfile(name="vs-default", algorithm_configuration_name="hnsw-cosine")]
    )
    
    client = SearchIndexClient(os.getenv('AZURE_SEARCH_ENDPOINT'), AzureKeyCredential(os.getenv('AZURE_SEARCH_KEY')))

    # -------- ITEMS --------
    # Optimized schema based on actual data structure and search requirements
    cv_fields = [
        # Primary key
        SimpleField(name="id", type=SearchFieldDataType.String, key=True, filterable=True),
        
        # Core searchable content fields
        SearchableField(name="content", type=SearchFieldDataType.String, analyzer_name="en.lucene"),

        SearchField(
            name="content_vector",
            type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
            searchable=True,
            vector_search_dimensions=dim,
            vector_search_profile_name="vs-default",
        ),
    ]

    cv_semantic = SemanticConfiguration(
        name="cv-semantic",
        prioritized_fields=SemanticPrioritizedFields(
            content_fields=[SemanticField(field_name="content")]
        ),
    )

    cv_index = SearchIndex(
        name=os.getenv('SEARCH_CV_INDEX_NAME'),
        fields=cv_fields,
        vector_search=vector_search_definition,
        semantic_search=SemanticSearch(
            configurations=[cv_semantic],
            default_configuration_name="cv-semantic"
        )
    )

    

    
    if reset:
        try:
            client.delete_index(cv_index.name)
        except Exception:
            pass

    try:
        client.create_index(cv_index)
    except HttpResponseError as hre:
        if hre.status_code == 409 or "already exists" in str(hre).lower():
            client.create_or_update_index(cv_index)
        else:
            raise
    except Exception as e:
        raise




