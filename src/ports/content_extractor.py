from abc import ABC, abstractmethod


class ContentExtractor(ABC):
    @abstractmethod
    def extract(self, url: str) -> str: ...
