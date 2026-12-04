"""业务路由汇总：所有模块共用一套资源路由，由领域服务完成分派。

场景固定路径路由必须排在动态 /api/{module} 资源路由之前注册，
否则 /api/scenario/state 等会被当成 module=scenario 分派。
"""
from app.routers import resource, scenario

ROUTERS = [scenario, resource]
