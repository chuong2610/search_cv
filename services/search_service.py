
from concurrent.futures import ThreadPoolExecutor
import json
import re
from typing import Any, Dict, List
from azure.search.documents import SearchClient
from azure.search.documents.models import VectorizedQuery
from azure.core.credentials import AzureKeyCredential
import os
import prompts
from services import llm_service
from services.llm_service import LLMService
from services.scoring import fuse_items

class SearchService:
    def __init__(self):
        # Initialize SearchClient with proper credentials
        # You need to provide endpoint, index_name, and credential
        
        endpoint = os.getenv("AZURE_SEARCH_ENDPOINT")
        key = os.getenv("AZURE_SEARCH_KEY") 
        index_name = os.getenv("AZURE_SEARCH_INDEX_NAME", "cv-index")
        
        if endpoint and key:
            self.cv = SearchClient(
                endpoint=endpoint,
                index_name=index_name,
                credential=AzureKeyCredential(key)
            )
        else:
            self.cv = None
            print("⚠️ Azure Search not configured - missing endpoint or key")

        self.executor = ThreadPoolExecutor(max_workers=4)    
            
        self.llm_service = LLMService()

    def search_cv(self, query: str, k: int = 10) -> Dict[str, Any]:
        plan = {"normalized_query": query, "search_parameters": {}}  # Default plan
        
        if self.llm_service and len(query.split()) >= 5:
            try:
                system_prompt = prompts.SYSTEM_PROMPT_PLANNING_SIMPLE
                user_prompt = prompts.USER_PROMPT_PLANNING_SIMPLE.format(user_query=query)
                plan_response = self.llm_service.chat(system_prompt, user_prompt)
                plan = json.loads(plan_response)
                print(f"✅ LLM plan created: {plan}")
            except Exception as e:
                print(f"⚠️ LLM normalization failed: {e}, using original query")
                plan = {"normalized_query": query, "search_parameters": {}}
        else:
            if not self.llm_service:
                print("⚠️ LLM service not available, using original query")
            else:
                print(f"📝 Query too short ({len(query.split())} words), keeping original")

        return self.search_cv_planned(query, plan, k)
    
    

    def search_cv_planned(self, query: str, plan: Dict[str, Any], k: int) -> Dict[str, Any]:
        normalized_query = plan.get("normalized_query", query)
        search_parameters = plan.get("search_parameters", {})

        if not isinstance(search_parameters, dict):
            search_parameters = {}

        search_parameters["top"] = k

        # try:
        #     results = self.cv.search(search_text=normalized_query, **search_parameters)
        #     items = [r for r in results]
        #     return {
        #         "query": query,
        #         "normalized_query": normalized_query,
        #         "search_parameters": search_parameters,
        #         "results": items,
        #         "count": len(items)
        #     }
        # except Exception as e:
        #     print(f"❌ Search failed: {e}")
        #     return {
        #         "query": query,
        #         "normalized_query": normalized_query,
        #         "search_parameters": search_parameters,
        #         "results": [],
        #         "count": 0,
        #         "error": str(e)
        #     }

        # Check if search client is available


        if not self.cv:
            return {
                "query": query,
                "normalized_query": normalized_query,
                "search_parameters": search_parameters,
                "results": [],
                "count": 0,
                "error": "Azure Search client not configured"
            }


        # search_kwargs = {
        #             "search_text": normalized_query,
        #             "query_type": "semantic",
        #             "top": int(k * 1.1),
        #             "select": ["id","content"]
        #     }
            
        # search_kwargs_temp = search_kwargs.copy()
        # search_kwargs_temp["query_type"] = "simple"
        # search_kwargs_temp["highlight_fields"] = "content"


        # text_res_local = self.cv.search(**search_kwargs_temp)
        
        # rows_local: List[Dict[str, Any]] = []
        
        # for d in text_res_local:
        #     rows_local.append({
        #         "id": d["id"],
        #         "doc": d,
        #         "_bm25": d["@search.score"],
        #         "_vector": 0.0
        #     })
        # return {
        #         "query": query,
        #         "normalized_query": normalized_query,
        #         "search_parameters": search_parameters,
        #         "results": rows_local,
        #         "count": len(rows_local)
        #     }
    



        

        # try:
        #     # search vector
        #     vector = self.llm_service.embed([normalized_query])[0]
        #     vector_search_kwargs = {
        #                 "search_text": None,
        #                 "vector_queries": [VectorizedQuery(vector=vector, fields="content_vector")],
        #                 "top": int(k * 1.2),
        #                 "select": ["content"]
        #             }
        #     results = list(self.cv.search(**vector_search_kwargs))
        #     return {
        #         "query": query,
        #         "normalized_query": normalized_query,
        #         "search_parameters": search_parameters,
        #         "results": results,
        #         "count": len(results)
        #     }
        # except Exception as e:
        #     print(f"❌ Vector search failed: {e}")
        #     return {
        #         "query": query,
        #         "normalized_query": normalized_query,
        #         "search_parameters": search_parameters,
        #         "results": [],
        #         "count": 0,
        #         "error": str(e)
        #     }


        def text_search():
            search_kwargs = {
                "search_text": normalized_query,
                "query_type": "semantic",
                "top": int(k * 1.1),
                "select": ["id", "content"]
            }
            
            search_kwargs_temp = search_kwargs.copy()
            search_kwargs_temp["query_type"] = "simple"
            search_kwargs_temp["highlight_fields"] = "content"


            text_res_local = self.cv.search(**search_kwargs_temp)
            
            rows_local: List[Dict[str, Any]] = []
            
            for d in text_res_local:
                rows_local.append({
                    "id": d["id"],
                    "doc": d,
                    "_bm25": d["@search.score"],
                    "_vector": 0.0
                })

            return rows_local

        def vector_search():
            try:
                # search vector
                vector = self.llm_service.embed([normalized_query])[0]
                vector_search_kwargs = {
                            "search_text": None,
                            "vector_queries": [VectorizedQuery(vector=vector, fields="content_vector")],
                            "top": int(k * 1.2),
                            "select": ["id", "content"]  # Include id field
                        }
                results = list(self.cv.search(**vector_search_kwargs))
                print(f"🔍 Vector search returned {len(results)} results")
                return results
            except Exception as e:
                print(f"❌ Vector search failed: {e}")
                return []  # Return empty list instead of None

        text_future = self.executor.submit(text_search)
        vector_future = self.executor.submit(vector_search)    

        text_results = text_future.result()
        vector_results = vector_future.result()  # Don't wrap in list() since it's already a list

        id_to_row = {r["id"]: r for r in text_results}
        vec_count = len(vector_results) if vector_results else 0
        print(f"📊 Text search results: {len(text_results)}")
        print(f"📊 Vector search results: {vec_count}")
        
        # Ensure vector_results is not None
        if vector_results is None:
            vector_results = []

        for d in vector_results:
            try:
                item_id = d.get("id")
                if not item_id:
                    continue
                score = d.get("@search.score", 0.0)

                if item_id in id_to_row:
                    # Merge vector score with existing text search result
                    id_to_row[item_id]["_vector"] = score
                else:
                    # New result from vector search only
                    id_to_row[item_id] = {
                        "id": item_id,
                        "doc": d,
                        "_bm25": 0.0,
                        "_semantic": 0.0,
                        "_vector": score,
                        "_business": 0.0,
                    }
            except Exception as e:
                print(f"❌ Error processing vector search result: {e}")
                continue

        items_to_fuse = list(id_to_row.values())
        
        all_fused_results = fuse_items(items_to_fuse)
        
        
        return {
            "query": query,
            "normalized_query": normalized_query,
            "search_parameters": search_parameters,
            "results": all_fused_results,
            "count": len(all_fused_results)
        }
        
            
