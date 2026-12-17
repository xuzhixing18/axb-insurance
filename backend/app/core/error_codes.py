"""全局错误码常量。

错误码是响应体中机器可读的标识，供前端/调用方做分支判断。
业务代码禁止直接使用魔法字符串，统一从本模块引用。

命名约定：模块前缀_错误语义，全部大写，单词用下划线分隔。
"""

# ---- 通用错误码 ----
INTERNAL_ERROR = "INTERNAL_ERROR"            # 未捕获的服务器内部错误
VALIDATION_ERROR = "VALIDATION_ERROR"        # 请求参数校验失败（422）
NOT_FOUND = "NOT_FOUND"                      # 路由/资源不存在（404）
METHOD_NOT_ALLOWED = "METHOD_NOT_ALLOWED"    # 请求方法不允许（405）
HTTP_ERROR = "HTTP_ERROR"                    # 其他框架层 HTTP 异常

# ---- 会话模块（chat_threads）----
CHAT_THREAD_NOT_FOUND = "CHAT_THREAD_NOT_FOUND"  # 会话不存在或不属于当前用户

# ---- 认证模块（auth）----
INVALID_CREDENTIALS = "INVALID_CREDENTIALS"  # 用户名或密码错误（登录失败统一返回，防用户枚举）
USERNAME_TAKEN = "USERNAME_TAKEN"            # 用户名已被占用
EMAIL_TAKEN = "EMAIL_TAKEN"                  # 邮箱已被注册
TOKEN_EXPIRED = "TOKEN_EXPIRED"              # access token 已过期
TOKEN_INVALID = "TOKEN_INVALID"              # access token 非法（缺失/格式/签名错误）