from db.database import container
import uuid

class CvRepository:
    def get_cv_by_id(self, cv_id: str):
        query = f"SELECT * FROM c WHERE c.id = '{cv_id}'"
        items = list(container.query_items(query=query, enable_cross_partition_query=True))
        return items[0] if items else None

    def save_cv(self, cv_data: dict):
        container.create_item(body=cv_data)
        return cv_data["id"]