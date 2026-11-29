# [parts/viewer/v9_routes.py] API 경로 표 · 설정 받기 (다른 부분 파일의 함수를 모두 모아 연결)
# (시작 파일이 불러오는 부분 파일입니다. 이 파일만 따로 실행하지 마세요)

GET_ROUTES = {
    "/api/v/status": g_status, "/api/v/photos": g_photos, "/api/v/photo": g_photo, "/api/v/pos": g_pos,
    "/api/v/years": g_years, "/api/v/days": g_days, "/api/v/people": g_people, "/api/v/places": g_places,
    "/api/v/folders": g_folders, "/api/v/map": g_map, "/api/v/onthisday": g_onthisday, "/api/v/tags": g_tags,
    "/api/v/stats": g_stats, "/api/v/ai/keywords": g_keywords, "/api/v/face/clusters": g_fclusters,
    "/api/v/face/faces": g_ffaces, "/vface": g_vface, "/api/v/ai/search": g_ai_search, "/vthumb": g_vthumb, "/vraw": g_vraw,
}
POST_ROUTES = {
    "/api/v/index": p_index, "/api/v/fav": p_fav, "/api/v/reveal": p_reveal, "/api/v/place-name": p_place_name,
    "/api/v/geocode": p_geocode, "/api/v/ai/start": p_ai_start, "/api/v/ai/stop": p_ai_stop,
    "/api/v/ai/retag": p_ai_retag, "/api/v/ai/keyword-add": p_keyword_add, "/api/v/ai/keyword-del": p_keyword_del,
    "/api/v/face/start": p_face_start, "/api/v/face/stop": p_face_stop, "/api/v/face/regroup": p_face_regroup,
    "/api/v/face/name": p_face_name, "/api/v/face/hide": p_face_hide, "/api/v/face/remove": p_face_remove,
    "/api/v/face/reset": p_face_reset, "/api/v/clear-cache": p_clear_cache,
    "/api/v/trash": p_trash,
    "/api/v/trash-bulk": p_trash_bulk,
    "/api/v/trash-stop": p_trash_stop,
}


def on_config(first, changed):
    init_db()
    if changed:
        AI_STATE["vecs"] = None
