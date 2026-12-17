class RentalRequestError(ValueError):
    pass


class RentalRequestNotFound(RentalRequestError):
    pass


class RentalRequestAlreadyPaused(RentalRequestError):
    pass


class RentalRequestAlreadyActive(RentalRequestError):
    pass


class PastDates(RentalRequestError):
    pass


class MissingDates(RentalRequestError):
    pass


class MicrodistrictUnavailable(RentalRequestError):
    pass


class NonPositivePrice(RentalRequestError):
    pass


class InvalidPriceRange(RentalRequestError):
    pass


class RentalRequestAlreadyExists(RentalRequestError):
    pass
