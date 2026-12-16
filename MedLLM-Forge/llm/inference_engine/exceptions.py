class InferenceError(RuntimeError):
    pass


class QueueCapacityError(InferenceError):
    pass


class ModelUnavailableError(InferenceError):
    pass


class RequestNotFoundError(InferenceError):
    pass
