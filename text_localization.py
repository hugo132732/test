import cv2


def text_localization(results, image, min_conf):
    for i in range(0, len(results["text"])):
        # extract the bounding box coordinates of the text region from
        # the current result
        x = results["left"][i]
        y = results["top"][i]
        w = results["width"][i]
        h = results["height"][i]
        # extract the OCR text itself along with the confidence of the
        # text localization
        text = results["text"][i]
        conf = int(results["conf"][i])

        # filter out weak confidence text localizations
        if conf > min_conf:
            # # display the confidence and text to our terminal
            # print("Confidence: {}".format(conf))
            # print("Text: {}".format(text))
            # print("")
            # # strip out non-ASCII text so we can draw the text on the image
            # # using OpenCV, then draw a bounding box around the text along
            # # with the text itself
            # text = "".join([c if ord(c) < 128 else "" for c in text]).strip()
            cv2.rectangle(image, (x, y), (x + w, y + h), (0, 255, 0), 2)
            # cv2.putText(image, text, (x, y - 10), cv2.FONT_HERSHEY_SIMPLEX,
            #             1.2, (0, 0, 255), 3)
    # # show the output image
    # cv2.namedWindow("image", cv2.WINDOW_NORMAL)
    # cv2.imshow("image", image)
    # cv2.waitKey(0)

    return image