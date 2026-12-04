"""Serve a disposable synthetic corpus to the local Knowledge Administration browser test."""

import argparse

import uvicorn

from scripts.test_knowledge_administration import seed_corpus
from scripts.test_knowledge_hub import app_fixture


if __name__ == "__main__":
    args=argparse.ArgumentParser()
    args.add_argument("--port",type=int,required=True)
    port=args.parse_args().port
    seed_corpus()
    app,_=app_fixture()
    uvicorn.run(app,host="127.0.0.1",port=port,access_log=False)
