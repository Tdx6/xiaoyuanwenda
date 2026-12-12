# -*- coding: utf-8 -*-
"""一键启动脚本：python run.py，然后浏览器访问 http://127.0.0.1:8018"""
import uvicorn

if __name__ == "__main__":
    port = 8018
    print(f"校园智能知识问答系统启动中… 访问 http://127.0.0.1:{port}")
    uvicorn.run("backend.app:app", host="127.0.0.1", port=port, reload=False)
