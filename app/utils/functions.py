import json, os

class DataBase:
    def __init__(self, path: str):
        self._path = path
        if not os.path.exists('data/'+path+'.json'):
            self.set_data({})

    def get_data(self) -> dict:
        with open(f"data/{self._path}.json", "r", encoding='utf-8') as file:
            return json.load(fp=file)

    def set_data(self, data: dict):
        with open(f"data/{self._path}.json", 'w', encoding='utf-8') as file:
            json.dump(data, file, indent=4, ensure_ascii=False)
