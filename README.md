# Recipe Parser Server
A simple application that proxies the [recipe-scrapers](https://github.com/hhursev/recipe-scrapers) functionality and provides it as a simple API.


## GET Route "/"
Returns a list of Domains where the library works

## GET Route "/example"
Returns a JSON Response example

## POST Route "/parse"
Expects a JSON HTML Body and URL. It will return the parsed JSON like the /example route.
Example:

``{ url: "https://recipe-url.example", content:"<html><body>....."``

## GET Route "/pull?url=abc"
Pulls the given URL abc and returns an json if available

## HTTP Buffering
Waitress keeps request and response buffers in memory instead of spilling them to temporary files. The `/parse` request body limit is 16 MiB; larger requests receive HTTP 413. This trades disk I/O for RAM use, which grows with the number and size of concurrent requests.

This configuration applies when starting with `python app.py`. Waitress output backpressure remains enabled (16 MiB high watermark), but a single application response chunk and the parsed HTML/JSON can still require additional memory. Limit concurrent traffic and container memory according to the workload; the request limit is not a process-wide RAM limit. Requests exactly at the limit are also rejected by Waitress 3.0.2.

This setting only covers HTTP buffering. The `/pull` and `/example` routes still download web pages in the application, separately from Waitress request buffering. Python imports and application logging can still cause I/O; this is not a guarantee of zero filesystem activity.

## Tests
Install `requirements.txt`, then run `python -m unittest discover -s tests -v` and `python -m pip check` (Python 3.12).
