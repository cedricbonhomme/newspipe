from newspipe.controllers.category import CategoryController
from newspipe.web.views.api.v2.common import api
from newspipe.web.views.api.v2.common import PyAggResourceExisting
from newspipe.web.views.api.v2.common import PyAggResourceMulti
from newspipe.web.views.api.v2.common import PyAggResourceNew


class CategoryNewAPI(PyAggResourceNew):
    controller_cls = CategoryController


class CategoryAPI(PyAggResourceExisting):
    controller_cls = CategoryController


class CategoriesAPI(PyAggResourceMulti):
    controller_cls = CategoryController


ns = api.namespace("categories", path="/", description="Categories")

ns.add_resource(CategoryNewAPI, "/category", endpoint="category_new")
ns.add_resource(CategoryAPI, "/category/<int:obj_id>", endpoint="category")
ns.add_resource(CategoriesAPI, "/categories", endpoint="categories")
