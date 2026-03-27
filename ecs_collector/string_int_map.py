class StringIntMap:
    """
    Class to create an object mapping locations in their string form to an integer.
    """
    def __init__(self):
        self.string_to_int_map = {}
        self.int_to_string_map = {}
        self.details = {}
        self.counter = 1

    def string(self, country, city, asn):
        """
        Returns integer corresponding to entered location, or adds new location entry.
        """
        string = country + city + str(asn)
        if string not in self.string_to_int_map:
            self.string_to_int_map[string] = self.counter
            self.int_to_string_map[self.counter] = string
            self.details[self.counter] = {'country': country, 'city': city, 'asn': asn}
            self.counter += 1
        return self.string_to_int_map[string]

    def detail(self, integer):
        """
        Returns location in a json format or None, when integer isn't mapped.
        """
        return self.details.get(integer, None)

    def print(self, integer):
        """
        Returns location as a string.
        """
        location = self.details.get(integer, None)
        if location is None:
            return "Unknown location"
        else:
            return location['country'] + "," + location['city'] + ",ASN" + str(location['asn'])
