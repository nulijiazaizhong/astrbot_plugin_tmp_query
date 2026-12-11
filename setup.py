#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
AstrBot-plugin-tmp-bot
欧卡2TMP查询插件 - Python辅助脚本
"""

from setuptools import setup

PACKAGE = "astrbot_plugin_tmp_bot"

setup(
    name="astrbot-plugin-tmp-bot",
    version="2.0.10",
    description="欧卡2TMP查询插件",
    author="BGYdook",
    author_email="",
    url="https://github.com/nulijiazaizhong/astrbot_plugin_tmp_query",
    license="GPL-3.0-only",
    packages=[
        PACKAGE,
        f"{PACKAGE}.clients",
        f"{PACKAGE}.config",
        f"{PACKAGE}.core",
        f"{PACKAGE}.features",
        f"{PACKAGE}.models",
        f"{PACKAGE}.render",
        f"{PACKAGE}.renderers",
        f"{PACKAGE}.repositories",
        f"{PACKAGE}.services",
        f"{PACKAGE}.utils",
    ],
    package_dir={PACKAGE: "."},
    package_data={PACKAGE: ["_conf_schema.json", "metadata.yaml", "TruckersMP-citties-name/*.md"]},
    install_requires=[
        "aiohttp>=3.8.0",
    ],
    classifiers=[
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Programming Language :: Python :: 3.13",
        "Operating System :: OS Independent",
        "Development Status :: 4 - Beta",
        "Intended Audience :: Developers",
        "Topic :: Communications :: Chat",
        "Topic :: Games/Entertainment",
    ],
    python_requires=">=3.11",
)
