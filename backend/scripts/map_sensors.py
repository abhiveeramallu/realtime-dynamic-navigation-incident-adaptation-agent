from app.config import Settings
from app.graph.graph_loader import GraphMLStore
from app.traffic.matching import match

if __name__=='__main__':
    print(match(GraphMLStore(Settings().graph_dir).load()))
