"""
Streamlit Community Cloud exposes configuration in st.secrets.
Mirror flat keys into os.environ so existing os.getenv(...) calls work unchanged.
"""
from __future__ import annotations

import os


def hydrate_streamlit_secrets_into_environ() -> None:
    try:
        import streamlit as st

        sec = st.secrets
    except Exception:
        return
    try:
        for key, val in sec.items():
            if isinstance(val, dict):
                continue
            if val is None:
                continue
            k = str(key).strip()
            if not k:
                continue
            if not os.environ.get(k):
                os.environ[k] = str(val)
    except Exception:
        return
