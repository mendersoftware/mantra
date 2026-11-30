"""
Copyright 2016 Rackspace

Licensed under the Apache License, Version 2.0 (the "License");
you may not use this file except in compliance with the License.
You may obtain a copy of the License at

    http://www.apache.org/licenses/LICENSE-2.0

Unless required by applicable law or agreed to in writing, software
distributed under the License is distributed on an "AS IS" BASIS,
WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
See the License for the specific language governing permissions and
limitations under the License.
"""

import falcon
import json

import xunitparser

from tetra.data.models.build import Build
from tetra.data.models.project import Project
from tetra.data.models.result import Result


def make_error_body(msg):
    return json.dumps({"error": msg})


class Resources(object):
    RESOURCE_CLASS = None

    def on_get(self, req, resp, **kwargs):
        resp.status = falcon.HTTP_200
        kwargs.update(req.params)
        results = self.RESOURCE_CLASS.get_all(**kwargs)
        resp.text = json.dumps(results)

    def on_post(self, req, resp, **kwargs):
        resp.status = falcon.HTTP_201
        data = req.stream.read()
        data_dict = json.loads(data)
        data_dict.update(kwargs)
        resource = self.RESOURCE_CLASS.from_dict(data_dict)
        created_resource = self.RESOURCE_CLASS.create(resource=resource)
        resp.text = json.dumps(created_resource.to_dict())


class Resource(object):
    RESOURCE_CLASS = None
    RESOURCE_ID_KEY = ""

    def on_get(self, req, resp, **kwargs):
        resp.status = falcon.HTTP_200
        resource_id = kwargs.get(self.RESOURCE_ID_KEY)
        result = self.RESOURCE_CLASS.get(resource_id=resource_id)
        resp.content_type = "application/json"
        if result:
            resp.text = json.dumps(result.to_dict())
        else:
            resp.status = falcon.HTTP_404
            resp.text = make_error_body(
                "{0} {1} not found.".format(self.RESOURCE_CLASS.__name__, resource_id)
            )

    def on_delete(self, req, resp, **kwargs):
        resp.status = falcon.HTTP_204
        resource_id = kwargs.get(self.RESOURCE_ID_KEY)
        self.RESOURCE_CLASS.delete(resource_id=resource_id)


class ProjectsResource(Resources):
    ROUTE = "/projects"
    RESOURCE_CLASS = Project


class ProjectResource(Resource):
    ROUTE = "/projects/{project_id:int}"
    RESOURCE_CLASS = Project
    RESOURCE_ID_KEY = "project_id"


class BuildsResource(Resources):
    ROUTE = "/projects/{project_id:int}/builds"
    RESOURCE_CLASS = Build

    def on_post(self, req, resp, **kwargs):
        resp.status = falcon.HTTP_201
        data = req.stream.read()
        data_dict = json.loads(data)
        data_dict.update(kwargs)

        resource = self.RESOURCE_CLASS.from_dict(data_dict)
        created_resource = self.RESOURCE_CLASS.create(resource=resource)
        created_dict = created_resource.to_dict()
        resp.text = json.dumps(created_dict)


class BuildResource(Resource):
    ROUTE = "/projects/{project_id:int}/builds/{build_id:int}"
    RESOURCE_CLASS = Build
    RESOURCE_ID_KEY = "build_id"


class LastCountByStatusResultsResource(Resources):
    ROUTE = "/projects/{project_id:int}/status/{status}/count/{count:int}"
    RESOURCE_CLASS = Result

    def on_get(self, req, resp, **kwargs):
        resp.status = falcon.HTTP_200
        kwargs.update(req.params)
        results = self.RESOURCE_CLASS.get_last_count_by_status(**kwargs)
        resp.text = json.dumps(results)


class LastCountByTestNameResultsResource(Resources):
    ROUTE = "/projects/{project_id:int}/test_name/{test_name}/count/{count:int}"
    RESOURCE_CLASS = Result

    def on_get(self, req, resp, **kwargs):
        resp.status = falcon.HTTP_200
        kwargs.update(req.params)
        results = self.RESOURCE_CLASS.get_last_count_by_test_name(**kwargs)
        resp.text = json.dumps(results)


class ProjectResultsResource(Resources):
    ROUTE = "/projects/{project_id:int}/results"
    RESOURCE_CLASS = Result


class ResultsResource(Resources):
    ROUTE = "/projects/{project_id:int}/builds/{build_id:int}/results"
    RESOURCE_CLASS = Result

    def on_post(self, req, resp, **kwargs):
        if self._is_junit_xml_request(req):
            return self._on_post_junitxml(req, resp, **kwargs)
        return super(ResultsResource, self).on_post(req, resp, **kwargs)

    def _is_junit_xml_request(self, req):
        return req.content_type and "application/xml" in req.content_type

    def _on_post_junitxml(self, req, resp, **kwargs):
        resp.status = falcon.HTTP_201

        suite, _ = xunitparser.parse(req.stream)
        results = [Result.from_junit_xml_test_case(case, **kwargs) for case in suite]
        response_data = Result.create_many(results, **kwargs)
        resp.text = json.dumps(response_data)


class ResultResource(Resource):
    ROUTE = "/projects/{project_id:int}/builds/{build_id:int}/results/{result_id:int}"
    RESOURCE_CLASS = Result
    RESOURCE_ID_KEY = "result_id"


class SpuriousResource(Resource):
    """Return data on our tests.

    Accepts the parameters:

    type: <none (default) | nightly>
    since_time: <int> (the time to return statistics from)
    status: <[list of statuses to query]> (default 'failed' and 'error')
    test_name: <none (default) | name>
    project: <project id or name> (optional)
    """

    ROUTE = "/tests/statistics/spurious-failures/"
    RESOURCE_CLASS = Result

    def on_get(self, req, resp, **kwargs):
        resp.status = falcon.HTTP_200
        kwargs.update(req.params)
        results = self.RESOURCE_CLASS.get_test_stats(**kwargs)
        resp.text = json.dumps(results)

class FalsePositiveResource(Resource):
    """Endpoint to mark/unmark test results as false positive."""

    ROUTE          = "/results/{result_id:int}/false-positive"
    RESOURCE_CLASS = Result
    RESOURCE_ID_KEY = "result_id"

    def on_get(self, req, resp, **kwargs):
        resp.status = falcon.HTTP_405
        resp.text   = json.dumps({"error": "Method Not Allowed"})

    def on_post(self, req, resp, result_id, **kwargs):
        resp.status = falcon.HTTP_200
        result = self.RESOURCE_CLASS.get(resource_id=result_id)
        result.tags['false_positive'] = True
        updated = self.RESOURCE_CLASS.update(resource=result)
        resp.text = json.dumps(updated.to_dict())

    def on_delete(self, req, resp, result_id, **kwargs):
        resp.status = falcon.HTTP_200
        result = self.RESOURCE_CLASS.get(resource_id=result_id)
        result.tags['false_positive'] = False
        updated = self.RESOURCE_CLASS.update(resource=result)
        resp.text = json.dumps(updated.to_dict())
