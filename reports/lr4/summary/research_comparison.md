# ЛР4. Результати PhotoChain на тлі досліджень

| Робота | Завдання і дані | Показник авторів | Результат PhotoChain | Обмеження зіставлення |
|---|---|---|---|---|
| Tan, Le, EfficientNetV2, ICML 2021 | Класифікація ImageNet ILSVRC2012; попереднє навчання на ImageNet21k | Top-1 accuracy 87,3% | Accuracy 81,88% на 2997 тестових фото Intel Image Classification | Різні набори, класи, архітектури та умови навчання |
| Liu та ін., ConvNeXt, CVPR 2022 | Класифікація ImageNet | Top-1 accuracy 87,8% для конфігурації авторів | Accuracy 81,88% на тесті Intel Image Classification | Різні набори, класи, розміри моделей та навчання |
| Ridnik та ін., ML-Decoder, WACV 2023 | Багатоміткова класифікація MS-COCO | mAP 91,1% у версії статті WACV | Micro-F1 0,4040 на ручній вибірці з 30 фото | Різні дані, мітки та метрики; значення не є безпосередньо зіставними |

## Аналіз

Числові результати наведено для контексту, а не для ранжування моделей. Результати EfficientNetV2 та ConvNeXt отримано на ImageNet, а PhotoChain перевірено на іншому наборі з шістьма категоріями. Для ML-Decoder використано mAP на MS-COCO, тоді як наведений результат PhotoChain є Micro-F1 на невеликій ручній вибірці. Тому за цією таблицею не можна стверджувати, що одна система загалом точніша за іншу.

Ручна вибірка PhotoChain містить лише 30 зображень і має одного анотатора. Для надійнішого висновку потрібні більша незалежна розмітка та оцінювання моделей на однакових даних за однаковою метрикою.

## Джерела

1. Tan M., Le Q. EfficientNetV2: Smaller Models and Faster Training. ICML, 2021. https://proceedings.mlr.press/v139/tan21a.html
2. Liu Z. та ін. A ConvNet for the 2020s. CVPR, 2022. https://arxiv.org/abs/2201.03545
3. Ridnik T. та ін. ML-Decoder: Scalable and Versatile Classification Head. WACV, 2023. https://openaccess.thecvf.com/content/WACV2023/papers/Ridnik_ML-Decoder_Scalable_and_Versatile_Classification_Head_WACV_2023_paper.pdf
4. PhotoChain. Результати тестування категорій: reports/lr3/test/test_metrics.csv.
5. PhotoChain. Ручна перевірка тегів: reports/lr3/test/manual_cnn_summary.json.
