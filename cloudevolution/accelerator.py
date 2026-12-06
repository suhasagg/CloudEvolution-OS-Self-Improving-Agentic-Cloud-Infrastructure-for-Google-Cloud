"""Real local accelerator microbenchmark (JAX); not a cloud cost claim."""
import time, statistics

def benchmark(size=512,repeats=5):
    if not 64<=size<=2048 or not 3<=repeats<=20:
        raise ValueError("benchmark budget")
    import jax
    import jax.numpy as jnp
    a=jnp.ones((size,size),dtype=jnp.float32)
    b=jnp.ones((size,size),dtype=jnp.float32)
    fn=jax.jit(lambda x,y:x@y)
    fn(a,b).block_until_ready()
    times=[]
    for _ in range(repeats):
        start=time.perf_counter()
        out=fn(a,b)
        out.block_until_ready()
        times.append(time.perf_counter()-start)
    return {"platform":jax.default_backend(),"device":str(jax.devices()[0]),"size":size,
            "median_seconds":statistics.median(times),"samples_seconds":times,
            "scope":"local matrix multiplication microbenchmark; not inference or end-to-end performance"}
