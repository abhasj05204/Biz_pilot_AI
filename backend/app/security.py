from starlette.responses import JSONResponse

class RequestBoundary:
    """Bound buffered API bodies, including requests without Content-Length."""
    def __init__(self, app, max_bytes=2*1024*1024):
        self.app=app
        self.max_bytes=max_bytes

    async def __call__(self, scope, receive, send):
        if scope['type']!='http':
            return await self.app(scope,receive,send)
        async def secure_send(message):
            if message['type']=='http.response.start':
                headers=list(message.get('headers',[]))
                managed=[(b'x-content-type-options',b'nosniff'),(b'x-frame-options',b'DENY'),
                         (b'referrer-policy',b'no-referrer'),(b'permissions-policy',b'camera=(), microphone=(), geolocation=()'),
                         (b'x-permitted-cross-domain-policies',b'none')]
                names={k for k,_ in managed}
                headers=[(k,v) for k,v in headers if k.lower() not in names]
                headers.extend(managed)
                if scope['path'].startswith('/api/'):
                    headers=[(k,v) for k,v in headers if k.lower()!=b'cache-control']
                    headers.append((b'cache-control',b'no-store'))
                message={**message,'headers':headers}
            await send(message)
        if scope['path'].startswith('/api/') and scope['method'] in ('POST','PUT','PATCH'):
            # Reject an oversized declared body before allocating or reading it.
            # The streaming check below remains authoritative when length is absent.
            lengths=[v for k,v in scope.get('headers',[]) if k.lower()==b'content-length']
            if lengths:
                try:
                    if len(lengths)!=1 or not lengths[0].isdigit():
                        raise ValueError()
                    length=int(lengths[0])
                except ValueError:
                    return await JSONResponse({'detail':'Invalid Content-Length'},status_code=400)(scope,receive,secure_send)
                if length>self.max_bytes:
                    return await JSONResponse({'detail':'Request body too large'},status_code=413)(scope,receive,secure_send)
            body=bytearray()
            while True:
                event=await receive()
                if event['type']=='http.disconnect':
                    return
                chunk=event.get('body',b'')
                if len(body)+len(chunk)>self.max_bytes:
                    return await JSONResponse({'detail':'Request body too large'},status_code=413)(scope,receive,secure_send)
                body.extend(chunk)
                if not event.get('more_body',False):
                    break
            delivered=False
            async def replay():
                nonlocal delivered
                if not delivered:
                    delivered=True
                    return {'type':'http.request','body':bytes(body),'more_body':False}
                return await receive()
            return await self.app(scope,replay,secure_send)
        return await self.app(scope,receive,secure_send)
