"""RBAC 权限矩阵与通用鉴权异常。"""


class PermissionDenied(Exception):
    """越权访问异常，用于 DBHelper 关键入口拦截。"""


ACTION_ROLE_MATRIX = {
    "public:get_all_colleges": {"anonymous", "student", "teacher", "admin"},
    "public:get_announcements": {"anonymous", "student", "teacher", "admin"},
    "student:view_profile": {"student"},
    "student:update_profile": {"student"},
    "student:view_schedule": {"student"},
    "student:view_transcript": {"student"},
    "student:enroll_drop_course": {"student"},
    "teacher:create_course": {"teacher"},
    "teacher:view_my_courses": {"teacher"},
    "teacher:view_student_index": {"teacher"},
    "teacher:view_course_students": {"teacher"},
    "teacher:add_student": {"teacher"},
    "teacher:add_students_by_college": {"teacher"},
    "teacher:update_score": {"teacher"},
    "teacher:toggle_course_lock": {"teacher"},
    "teacher:apply_makeup": {"teacher"},
    "teacher:view_makeups": {"teacher"},
    "teacher:update_makeup_score": {"teacher"},
    "teacher:finish_makeup": {"teacher"},
    "teacher:publish_announcement": {"teacher"},
    "admin:view_users": {"admin"},
    "admin:update_user": {"admin"},
    "admin:delete_user": {"admin"},
    "admin:view_sensitive_full": {"admin"},
    "admin:view_schedule": {"admin"},
    "admin:adjust_course": {"admin"},
    "admin:view_course_students": {"admin"},
    "admin:remove_student_from_course": {"admin"},
    "admin:publish_announcement": {"admin"},
    "admin:delete_announcement": {"admin"},
    "admin:security_center": {"admin"},
    "admin:rollback_profile_change": {"admin"},
    "common:hide_announcement": {"student", "teacher", "admin"},
    "common:login": {"anonymous"},
    "common:register": {"anonymous"},
}


def can_role_access(role, action):
    """判断角色是否在权限矩阵中被允许。"""
    normalized_role = role or "anonymous"
    allowed_roles = ACTION_ROLE_MATRIX.get(action, set())
    return normalized_role in allowed_roles


def permission_message(role, action):
    """生成统一的友好拒绝提示。"""
    normalized_role = role or "匿名用户"
    return f"当前角色 {normalized_role} 无权执行操作：{action}。"
