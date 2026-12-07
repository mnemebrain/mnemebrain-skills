def test_cpu_pinned_and_lite_importable():
    import os, pilot0  # noqa: F401
    from mnemebrain_core.memory import BeliefMemory  # noqa: F401
    assert os.environ["CUDA_VISIBLE_DEVICES"] == ""
