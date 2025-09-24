from calendar import c
import os
from typing import Optional
from azure.search.documents.indexes.models import (
    SearchIndexerDataContainer,
    SearchIndexerDataSourceConnection,
    SearchIndexer,
    IndexingSchedule,
    IndexingParameters,
    FieldMapping,
    OutputFieldMappingEntry,
    SearchIndexerSkillset,
    InputFieldMappingEntry,
    SoftDeleteColumnDeletionDetectionPolicy,
    HighWaterMarkChangeDetectionPolicy,
)
from azure.search.documents.indexes.models import AzureOpenAIEmbeddingSkill
from azure.search.documents.indexes import SearchIndexerClient
from azure.core.credentials import AzureKeyCredential
from azure.core.exceptions import ResourceNotFoundError, ResourceExistsError, HttpResponseError
from dotenv import load_dotenv
load_dotenv()

class AzureIndexerManager:
    def __init__(self):
        """Initialize the indexer client."""
        self.client = SearchIndexerClient(os.getenv('AZURE_SEARCH_ENDPOINT'), AzureKeyCredential(os.getenv('AZURE_SEARCH_KEY')))
        self.cv_index_name = os.getenv('SEARCH_CV_INDEX_NAME')

        self.cv_indexer_name = self.cv_index_name + "-indexer"

        self.cv_data_source_name = self.cv_index_name + "-datasource"

        self.cv_skillset_name = self.cv_index_name + "-skillset"

    def create_cosmos_data_source(
        self, 
        name: str, 
        container_name: str, 
        query: Optional[str] = None,
        enable_soft_delete: bool = True,  
        soft_delete_column: str = "is_active",
        soft_delete_marker: str = "false"
    ) -> SearchIndexerDataSourceConnection:
        cosmos_connection_string = (
            f"AccountEndpoint={os.getenv('COSMOS_ENDPOINT')};"
            f"AccountKey={os.getenv('COSMOS_KEY')};"
            f"Database={os.getenv('COSMOS_DB_NAME')}"
        )
        
        container = SearchIndexerDataContainer(
            name=container_name,
            query=query
        )
        
        change_detection_policy = HighWaterMarkChangeDetectionPolicy(
            high_water_mark_column_name="_ts"
        )
        
        deletion_policy = None
        if enable_soft_delete:
            deletion_policy = SoftDeleteColumnDeletionDetectionPolicy(
                soft_delete_column_name=soft_delete_column,
                soft_delete_marker_value=soft_delete_marker
            )
        
        data_source = SearchIndexerDataSourceConnection(
            name=name,
            type="cosmosdb",
            connection_string=cosmos_connection_string,
            container=container,
            data_change_detection_policy=change_detection_policy,
            data_deletion_detection_policy=deletion_policy,
            description=f"Cosmos DB data source for {container_name} container with change and deletion tracking"
        )
        
        return data_source    
    
    def create_cv_skillset(self) -> SearchIndexerSkillset:
        skills = []
        
        embedding_skill = AzureOpenAIEmbeddingSkill(
            name="embed-abstract",
            description="Embed cv content via Azure OpenAI",
            context="/document",
            resource_url=os.getenv('AZURE_OPENAI_ENDPOINT'),
            api_key=os.getenv('AZURE_OPENAI_API_KEY'),
            deployment_name=os.getenv('AZURE_OPENAI_EMBED_MODEL'),
            model_name=os.getenv('AZURE_OPENAI_EMBED_MODEL'),
            inputs=[InputFieldMappingEntry(name="text", source="/document/content")],
            outputs=[OutputFieldMappingEntry(name="embedding", target_name="content_vector")],
        )
            
        skills.append(embedding_skill)
        
        skillset = SearchIndexerSkillset(
            name=self.cv_skillset_name,
            description="Simple embedding of cv content",
            skills=skills,
        )
        
        return skillset
    
    def create_cv_indexer(self) -> SearchIndexer:
        field_mappings = [
            FieldMapping(source_field_name="id", target_field_name="id"),
            FieldMapping(source_field_name="content", target_field_name="content")
        ]
        
        # Output field mappings for computed fields (using raw dict due to SDK/API mismatch)
        output_field_mappings = []
        
        # Use raw dict to match REST API schema
        output_field_mappings.append({
            "sourceFieldName": "/document/content_vector",
            "targetFieldName": "content_vector"
        })
        
        # Indexing parameters for high-water mark change detection
        # Note: No configuration needed for Cosmos DB (dataToExtract/parsingMode not supported)
        # Reduced batch size to avoid Azure OpenAI rate limiting
        parameters = IndexingParameters(
            batch_size=50,                  # Reduced from 100 to avoid rate limits
            max_failed_items=10,
            max_failed_items_per_batch=3    # Reduced to fail faster
        )
        
        # Schedule for automatic runs (every 5 minutes)
        # schedule = IndexingSchedule(interval="PT5M")  # ISO 8601 duration format
        
        # Create indexer with skillset 
        indexer = SearchIndexer(
            name=self.cv_index_name,
            data_source_name=self.cv_data_source_name,
            target_index_name=self.cv_index_name,
            skillset_name=self.cv_skillset_name,
            field_mappings=field_mappings,
            output_field_mappings=output_field_mappings,
            parameters=parameters,
            # schedule=schedule,
            description="Indexer for items with abstract embeddings only"
        )
        
        return indexer
    
    def _cleanup_indexers(self, verbose: bool = False) -> None:
        """Clean up existing indexers, skillsets, and data sources."""
        if verbose:
            print("🧹 Cleaning up existing indexer resources...")
        
        resources_to_delete = [
            ("indexer", [self.cv_index_name]),
            ("skillset", [self.cv_skillset_name]),
            ("data_source_connection", [self.cv_data_source_name])
        ]
        
        for resource_type, names in resources_to_delete:
            for name in names:
                try:
                    if resource_type == "indexer":
                        self.client.delete_indexer(name)
                    elif resource_type == "skillset":
                        self.client.delete_skillset(name)
                    elif resource_type == "data_source_connection":
                        self.client.delete_data_source_connection(name)
                    
                    if verbose:
                        print(f"🗑️ Deleted {resource_type}: {name}")
                        
                except ResourceNotFoundError:
                    if verbose:
                        print(f"ℹ️ {resource_type} {name} not found (already deleted)")
                except Exception as e:
                    if verbose:
                        print(f"⚠️ Failed to delete {resource_type} {name}: {e}")

    def _create_or_update_data_source(self, data_source: SearchIndexerDataSourceConnection) -> None:
        try:
            self.client.create_data_source_connection(data_source)
        except ResourceExistsError:
            self.client.create_or_update_data_source_connection(data_source)
        except HttpResponseError as e:
            if e.status_code == 409 or "already exists" in str(e).lower():
                self.client.create_or_update_data_source_connection(data_source)
            else:
                raise

    def _create_or_update_skillset(self, skillset: SearchIndexerSkillset) -> None:
        try:
            self.client.create_skillset(skillset)
        except ResourceExistsError:
            self.client.create_or_update_skillset(skillset)
        except HttpResponseError as e:
            if e.status_code == 409 or "already exists" in str(e).lower():
                self.client.create_or_update_skillset(skillset)
            else:
                raise
        
              
    def _create_or_update_indexer(self, indexer: SearchIndexer) -> None:
        try:
            self.client.create_indexer(indexer)
        except ResourceExistsError:
            self.client.create_or_update_indexer(indexer)
        except HttpResponseError as e:
            if e.status_code == 409 or "already exists" in str(e).lower():
                self.client.create_or_update_indexer(indexer)
            else:
                raise

    def setup_indexers(self, reset: bool = False) -> None:
        try:
            # Delete existing resources if reset is requested
            if reset:
                self._cleanup_indexers()

            # 1. Create or update data sources
            cv_ds = self.create_cosmos_data_source(
                self.cv_data_source_name, 
                os.getenv("COSMOS_CONTAINER_NAME"),
                "SELECT * FROM c WHERE c._ts >= @HighWaterMark ORDER BY c._ts",
                enable_soft_delete=True,
                soft_delete_column="is_active",
                soft_delete_marker="false"
            )

            self._create_or_update_data_source(cv_ds)

            # 2. Create or update skillsets
            cv_skillset = self.create_cv_skillset()
            self._create_or_update_skillset(cv_skillset)

            # 3. Create or update indexers
            cv_indexer = self.create_cv_indexer()

            self._create_or_update_indexer(cv_indexer)

            # 4. Run indexers once to populate data
            self.client.run_indexer(cv_indexer.name)

        except Exception as e:
            raise RuntimeError(f"Failed to setup indexers: {e}") from e
        

def setup_azure_indexers(
    reset: bool = False
) -> None:
    manager = AzureIndexerManager()
    manager.setup_indexers(reset=reset)